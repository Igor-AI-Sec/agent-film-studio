#!/usr/bin/env python3
"""fade_gate.py - measures how background beds and continuous sound effects enter and leave.

Why it exists: while making long documentaries, fade-ins and fade-outs were typed by hand into sound plans and
nothing measured them. Background beds and continuous effects (sea, wind, crowd) kept starting and
stopping in 0.1-0.4 s; every one of eleven episodes of one chapter had at least one audible hard cut.
The gate measures the audio itself, independently of what the plan claims.

Rules
  bed (kind "bed"):  fades in and out over >= 1.0 s; a bed shorter than 4 s over >= 25 % of its
                     length, at least 0.6 s.
  effect (kind "sfx") with a "character":
      "continuous" (sea, wind, hiss, fabric) >= 0.3 s in and out
      "crowd"      (applause, murmur)        >= 0.3 s in, >= 1.0 s out
      "impact"     (tick, stamp, crack)      may be sharp
      "action"     (steps, pen, chalk)       may be sharp: starts and stops with the motion on screen
  an effect longer than 1.5 s without "character" fails; an unknown character fails.
  narration pause: a bed or a continuous/crowd effect whose fade falls where the narration is below
      -40 dBFS for >= 0.2 s (within +/-0.3 s of the fade) needs 1.0 s (pass --voice to enable).
      After the narration file ends there is silence, which counts as a pause.
  a planned "fade_in"/"fade_out" shorter than required fails even if the audio happens to pass.
  two items with the same id are a usage error, because results and exceptions go by id.
  an item that is not fully inside the stem, or one whose level is never reached, fails: it could not be measured.

Measurement
  RMS envelope, 100 ms window, 10 ms hop; item level L = 70th percentile of the envelope inside the
  item; a transition is the time between L-30 dB and L-2 dB. Required: measured >= 0.6 x rule (a linear
  amplitude fade of T seconds measures about 0.76 T; a hard cut about 0.06 s).
  Items that overlap on the same stem cannot be measured separately: warning (fail with
  --strict-overlap). Render each item on its own stem if that matters.

Usage
  python fade_gate.py --stem STEM.wav --items ITEMS.json [--voice VOICE.wav]
                      [--exceptions EXCEPTIONS.json] [--json RESULT.json] [--strict-overlap]
  ITEMS.json: [{"id", "kind": "bed"|"sfx", "start", "end" (seconds in the stem),
                "character"?, "fade_in"?, "fade_out"?, "note"?}]

Exit codes: 0 transitions OK, 1 blocked, 2 usage error.
Standard library only. WAV files are read with their own sample rate (16- or 32-bit PCM); other
formats are decoded with FFmpeg if it is available.
"""
import argparse
import array
import datetime
import json
import math
import os
import shutil
import subprocess
import sys
import wave

H = 100                      # envelope frames per second (10 ms hop)
WIN = 10                     # RMS window in envelope frames (100 ms)
G_HI, G_LO = -2.0, -30.0     # transition = time between L-30 dB and L-2 dB
FACTOR = 0.6                 # measured transition must be >= FACTOR x rule
LONG_SFX = 1.5               # effects longer than this need a "character"
CHARACTERS = {"impact": (0.0, 0.0), "action": (0.0, 0.0), "continuous": (0.3, 0.3), "crowd": (0.3, 1.0)}
PAUSE_DB, PAUSE_PAD, PAUSE_MIN, PAUSE_REQ = -40.0, 0.3, 0.2, 1.0
LOUDER_DB = 5.0              # warn when a bed is this much louder than the median of the other beds


class UsageError(Exception):
    pass


# ---------------------------------------------------------------- audio
def _decode_with_ffmpeg(path, reason):
    ff = os.environ.get("FFMPEG") or shutil.which("ffmpeg")
    if not ff:
        raise UsageError(f"cannot read {path} as 16/32-bit PCM WAV ({reason}) and FFmpeg is not available")
    sr = 48000  # explicit conversion: the rate is stated, never assumed
    r = subprocess.run([ff, "-nostdin", "-v", "error", "-i", path, "-f", "s16le", "-ac", "1", "-ar", str(sr), "-"],
                       capture_output=True, stdin=subprocess.DEVNULL)
    if r.returncode or not r.stdout:
        raise UsageError(f"FFmpeg could not decode {path}")
    a = array.array("h")
    a.frombytes(r.stdout[: len(r.stdout) // 2 * 2])
    if sys.byteorder == "big":
        a.byteswap()
    return [v / 32768.0 for v in a], sr


def read_audio(path):
    """Return (mono samples as floats in [-1, 1], sample rate)."""
    if not os.path.isfile(path):
        raise UsageError(f"missing file: {path}")
    try:
        with wave.open(path, "rb") as w:
            sr, ch, sw, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
            raw = w.readframes(n)
    except (wave.Error, EOFError) as e:
        return _decode_with_ffmpeg(path, e)
    if sw == 2:
        a, scale = array.array("h"), 32768.0
    elif sw == 4:
        a = array.array("i" if array.array("i").itemsize == 4 else "l")
        scale = 2147483648.0
    else:
        return _decode_with_ffmpeg(path, f"{8 * sw}-bit PCM")
    a.frombytes(raw)
    if sys.byteorder == "big":
        a.byteswap()
    if ch == 1:
        return [v / scale for v in a], sr
    k = scale * ch
    return [sum(a[i:i + ch]) / k for i in range(0, len(a) - ch + 1, ch)], sr


def envelope(x, sr):
    """RMS envelope in dBFS: H frames per second, centred WIN-frame window (zero padded at the ends)."""
    n = int(len(x) * H // sr)
    power = []
    for k in range(n):
        a, b = int(k * sr / H), int((k + 1) * sr / H)
        seg = x[a:b]
        power.append(sum(v * v for v in seg) / len(seg) if seg else 0.0)
    pre = [0.0]
    for p in power:
        pre.append(pre[-1] + p)
    half = WIN // 2
    return [10 * math.log10((pre[min(n, i + half)] - pre[max(0, i - half)]) / WIN + 1e-14) for i in range(n)]


def percentile(values, q):
    s = sorted(values)
    pos = (len(s) - 1) * q
    lo = int(math.floor(pos))
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


# ---------------------------------------------------------------- rules
def requirement(item):
    d = item["end"] - item["start"]
    if item["kind"] == "bed":
        r = 1.0 if d >= 4 else max(0.6, 0.25 * d)
        return r, r
    return CHARACTERS.get(item.get("character"), (0.0, 0.0))


def load_items(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            items = json.load(f)
    except (OSError, ValueError) as e:
        raise UsageError(f"cannot read items {path}: {e}")
    if not isinstance(items, list) or not items:
        raise UsageError("items file must be a non-empty JSON list")
    out = []
    for i, q in enumerate(items):
        try:
            item = dict(q, id=str(q["id"]), kind=q["kind"], start=float(q["start"]), end=float(q["end"]))
        except (KeyError, TypeError, ValueError):
            raise UsageError(f"item #{i + 1}: needs id, kind, start, end")
        if item["kind"] not in ("bed", "sfx"):
            raise UsageError(f"item {item['id']}: kind must be 'bed' or 'sfx'")
        if item["end"] <= item["start"]:
            raise UsageError(f"item {item['id']}: end must be after start")
        if any(p["id"] == item["id"] for p in out):
            raise UsageError(f"item {item['id']}: the same id is used twice; every sound needs its own id")
        out.append(item)
    return out


def exception_problem(e):
    """Why an exception entry does not count, or None."""
    entry, reason, expires = e.get("approved_in"), e.get("reason"), e.get("expires")
    if isinstance(entry, bool) or not any(c.isdigit() for c in str(entry)):
        return "no approved_in entry number"
    if not isinstance(reason, str) or not reason.strip():
        return "no reason"
    if expires is not None:
        try:
            last = datetime.datetime.strptime(str(expires), "%Y-%m-%d").date()
        except ValueError:
            return f"expires is not a YYYY-MM-DD date: {expires}"
        if last.isoformat() != str(expires):
            return f"expires is not a YYYY-MM-DD date: {expires}"
        if last < datetime.date.today():
            return f"expired {expires}"
    return None


def load_exceptions(path):
    """Only entries for this gate with an approval entry number, a reason and no expired or unreadable date count."""
    if not path:
        return [], []
    try:
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        raise UsageError(f"cannot read exceptions {path}: {e}")
    valid, ignored = [], []
    for e in data.get("exceptions", []):
        if e.get("gate") != "fade":
            continue
        problem = exception_problem(e)
        if problem:
            ignored.append(f"{e.get('item')}/{e.get('rule')}: {problem}")
        else:
            valid.append(e)
    return valid, ignored


# ---------------------------------------------------------------- gate
def run(args):
    items = load_items(args.items)
    exceptions, ignored = load_exceptions(args.exceptions)
    x, sr = read_audio(args.stem)
    E = envelope(x, sr)
    N = len(E)
    VE = None
    if args.voice:
        vx, vsr = read_audio(args.voice)
        VE = envelope(vx, vsr)
        VE += [-140.0] * (N - len(VE))   # after the narration file ends there is silence, which is a pause too

    fails, warns, results = [], [], []

    def fail(item, rule, text):
        fails.append({"item": item["id"], "rule": rule, "text": text})

    def ix(t):
        return int(round(t * H))

    def in_pause(t0, t1):
        if VE is None:
            return False
        a, b = max(0, ix(t0 - PAUSE_PAD)), min(len(VE), ix(t1 + PAUSE_PAD))
        run_len = 0
        for v in VE[a:b]:
            run_len = run_len + 1 if v < PAUSE_DB else 0
            if run_len >= int(PAUSE_MIN * H):
                return True
        return False

    if VE is None:
        warns.append("no --voice track: the narration-pause rule was not checked")

    bed_levels = {}
    for q in items:
        name, d = q["id"], q["end"] - q["start"]
        ri, ro = requirement(q)
        r = {"id": name, "kind": q["kind"], "start": q["start"], "end": q["end"],
             "character": q.get("character"), "req_in": ri, "req_out": ro}
        if q["kind"] == "sfx":
            ch = q.get("character")
            if ch is not None and ch not in CHARACTERS:
                fail(q, "character", f"{name}: unknown character '{ch}' (impact, action, continuous, crowd)")
            if d > LONG_SFX and ch is None:
                fail(q, "character", f"{name}: effect of {d:.2f} s without a 'character'")
        if "fade_in" in q and float(q["fade_in"]) < ri - 1e-6:
            fail(q, "fade_in", f"{name}: planned fade-in {q['fade_in']} s, required >= {ri:.2f} s")
        if "fade_out" in q and float(q["fade_out"]) < ro - 1e-6:
            fail(q, "fade_out", f"{name}: planned fade-out {q['fade_out']} s, required >= {ro:.2f} s")

        a, b = ix(q["start"]), ix(q["end"])
        m0, m1 = ix(q["start"] + max(ri, 0.3)), ix(q["end"] - max(ro, 0.3))
        core = E[max(0, m0):min(N, m1)] if m1 - m0 >= 10 else E[max(0, a + (b - a) // 3):min(N, b - (b - a) // 3 + 1)]
        if a < 0 or b > N + 1 or not core:   # one envelope frame (10 ms) of tolerance at the end
            fail(q, "outside", f"{name}: item {q['start']:.2f}-{q['end']:.2f} s is not fully inside the stem (0.00-{N / H:.2f} s); it was not measured")
            results.append(r)
            continue
        L = percentile(core, 0.70)
        r["level_dbfs"] = round(L, 1)
        if q["kind"] == "bed":
            bed_levels[name] = 10 * math.log10(sum(10 ** (v / 10) for v in core) / len(core))

        def overlapping(t0, t1):
            return [p["id"] for p in items if p is not q and p["start"] < t1 and p["end"] > t0]

        if ri > 0:
            ov = overlapping(q["start"] - 0.5, q["start"] + ri + 0.3)
            if ov:
                r["in_measured"] = "skipped (overlap)"
                msg = f"{name}: overlaps {', '.join(ov)} at the fade-in; cannot be measured on a shared stem"
                fail(q, "overlap", msg) if args.strict_overlap else warns.append(msg)
            else:
                s0 = max(0, a - 50)
                hi = next((i for i in range(s0, min(N, b)) if E[i] >= L + G_HI), None)
                lo = next((i for i in range(hi, s0 - 1, -1) if E[i] < L + G_LO), None) if hi is not None else None
                if hi is None:
                    r["in_measured"] = "level not reached"
                    fail(q, "fade_in", f"{name}: level not reached, fade-in cannot be measured")
                elif lo is None:
                    r["in_measured"] = 0.0
                    fail(q, "fade_in", f"{name}: already audible 0.5 s before the item; fade-in cannot be measured")
                else:
                    t = (hi - lo) / H
                    r["in_measured"], r["in_window"] = round(t, 2), [round(lo / H, 2), round(hi / H, 2)]
                    if t < FACTOR * ri:
                        fail(q, "fade_in", f"{name}: fade-in heard in {t:.2f} s, required >= {ri:.2f} s (measured >= {FACTOR * ri:.2f} s)")
        if ro > 0:
            ov = overlapping(q["end"] - ro - 0.3, q["end"] + 0.5)
            if ov:
                r["out_measured"] = "skipped (overlap)"
                msg = f"{name}: overlaps {', '.join(ov)} at the fade-out; cannot be measured on a shared stem"
                fail(q, "overlap", msg) if args.strict_overlap else warns.append(msg)
            else:
                s1 = min(N, b + 50)
                hi = next((i for i in range(min(N, b) - 1, max(0, a) - 1, -1) if E[i] >= L + G_HI), None)
                lo = next((i for i in range(hi, s1) if E[i] < L + G_LO), None) if hi is not None else None
                if hi is None:
                    r["out_measured"] = "level not reached"
                    fail(q, "fade_out", f"{name}: level not reached, fade-out cannot be measured")
                elif lo is None:
                    r["out_measured"] = 0.0
                    fail(q, "fade_out", f"{name}: still audible 0.5 s after the item; fade-out cannot be measured")
                else:
                    t = (lo - hi) / H
                    r["out_measured"], r["out_window"] = round(t, 2), [round(hi / H, 2), round(lo / H, 2)]
                    if t < FACTOR * ro:
                        fail(q, "fade_out", f"{name}: fade-out heard in {t:.2f} s, required >= {ro:.2f} s (measured >= {FACTOR * ro:.2f} s)")

        if q["kind"] == "bed" or q.get("character") in ("continuous", "crowd"):
            for side, req, window, planned, measured in (
                ("fade_in", ri, r.get("in_window") or [q["start"], q["start"] + float(q.get("fade_in", ri))], q.get("fade_in"), r.get("in_measured")),
                ("fade_out", ro, r.get("out_window") or [q["end"] - float(q.get("fade_out", ro)), q["end"]], q.get("fade_out"), r.get("out_measured")),
            ):
                if req >= PAUSE_REQ or not in_pause(*window):
                    continue
                r[side + "_in_narration_pause"] = True
                where = f"{window[0]:.2f}-{window[1]:.2f} s"
                if planned is not None and float(planned) < PAUSE_REQ - 1e-6:
                    fail(q, side, f"{name}: {side} at {where} falls in a narration pause; planned {planned} s, required >= {PAUSE_REQ} s")
                elif isinstance(measured, float) and measured < FACTOR * PAUSE_REQ:
                    fail(q, side, f"{name}: {side} at {where} falls in a narration pause; heard in {measured:.2f} s, required >= {PAUSE_REQ} s (measured >= {FACTOR * PAUSE_REQ:.2f} s)")
        results.append(r)

    for k, v in bed_levels.items():
        others = sorted(w for j, w in bed_levels.items() if j != k)
        if len(others) >= 2:
            med = percentile(others, 0.5)
            if v - med > LOUDER_DB:
                warns.append(f"{k}: bed is {v - med:.1f} dB louder than the median of the other beds")

    # exceptions: a failure is waived only by a matching entry with an approval number
    blocking, waived = [], []
    for f in fails:
        ex = next((e for e in exceptions if str(e.get("item")) == f["item"] and e.get("rule") in (f["rule"], "*")), None)
        (waived if ex else blocking).append(dict(f, approved_in=ex["approved_in"]) if ex else f)

    print(f"Fade gate: {os.path.basename(args.stem)} ({len(items)} item{'' if len(items) == 1 else 's'}, {sr} Hz, {N / H:.2f} s)")
    for r in results:
        if r["req_in"] or r["req_out"]:
            tag = r["kind"] + ("/" + r["character"] if r.get("character") else "")
            print(f"  {r['id']} {r['start']:.1f}-{r['end']:.1f} s {tag}: fade-in {r.get('in_measured', '-')} s "
                  f"(req {r['req_in']:.2f}), fade-out {r.get('out_measured', '-')} s (req {r['req_out']:.2f}), "
                  f"level {r.get('level_dbfs', '-')} dBFS")
    for w in warns:
        print("WARN:", w)
    for i in ignored:
        print("IGNORED EXCEPTION:", i)
    for f in waived:
        print(f"WAIVED ({f['approved_in']}):", f["text"])
    for f in blocking:
        print("FAIL:", f["text"])
    code = 1 if blocking else 0
    print(f"RESULT: CODE {code}" + (f", {len(blocking)} failure(s)" if blocking else ", transitions OK"))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump({"items": results, "failures": blocking, "waived": waived, "warnings": warns,
                       "ignored_exceptions": ignored, "code": code}, fh, indent=1)
    return code


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Measure fade-ins and fade-outs of beds and continuous effects.")
    p.add_argument("--stem", required=True, help="audio stem to measure (WAV)")
    p.add_argument("--items", required=True, help="JSON list of items on that stem")
    p.add_argument("--voice", help="narration track on the same time axis (enables the pause rule)")
    p.add_argument("--exceptions", help="exceptions file (see exceptions.example.json)")
    p.add_argument("--json", help="write the result as JSON")
    p.add_argument("--strict-overlap", action="store_true", help="fail instead of warn on overlapping items")
    args = p.parse_args(argv)   # argparse exits with code 2 on bad arguments
    try:
        return run(args)
    except UsageError as e:
        print("USAGE ERROR:", e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
