#!/usr/bin/env python3
"""run_demo.py - the studio's flow on a synthetic 8-second scene: plan -> gates -> owner consent -> render -> mux with gate.

  python demo/run_demo.py                                 # plan + gates, then stops and asks for render consent
  python demo/run_demo.py --approve-render <render_id>    # the owner's yes for THIS plan: render + mux + checks
  python demo/run_demo.py --plan demo/plan_bad.json       # monotonous plan: the variety gate blocks it
  python demo/run_demo.py --bad-fades                     # hard-cut background bed: the fade gate blocks it

Every run writes into a new folder demo/out/<render_id>/run_NNN (never overwritten).
Needs: Python 3.10+, Node.js (variety gate); FFmpeg + ffprobe only for the render step.
Exit codes: 0 done, 1 a gate blocked, 2 usage error, 3 stopped and waiting for the owner's render consent.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import synthetic  # noqa: E402

RENDERER = "synthetic-rects-1"
GATES = os.path.join(ROOT, "gates")


def step(n, text):
    print(f"\n[{n}/6] {text}")


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    out = (r.stdout + r.stderr).rstrip()
    print("    " + out.replace("\n", "\n    "))
    return r.returncode


def tool(name):
    return os.environ.get(name.upper()) or shutil.which(name)


def new_run_dir(base):
    os.makedirs(base, exist_ok=True)
    n = 1 + max([int(d[4:]) for d in os.listdir(base) if d.startswith("run_") and d[4:].isdigit()] or [0])
    path = os.path.join(base, f"run_{n:03d}")
    os.makedirs(path)
    return path


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Synthetic demo of plan -> gate -> render.")
    p.add_argument("--plan", default=os.path.join(HERE, "plan.json"))
    p.add_argument("--approve-render", default="", help="the render id the owner approved")
    p.add_argument("--bad-fades", action="store_true", help="cut the background bed hard (to see the gate block)")
    p.add_argument("--out", default=os.path.join(HERE, "out"))
    a = p.parse_args(argv)

    # 1. plan --------------------------------------------------------------------
    step(1, "plan")
    try:
        with open(a.plan, encoding="utf-8") as f:
            plan = json.load(f)
        shots, fps, w, h = plan["shots"], int(plan["fps"]), int(plan["width"]), int(plan["height"])
    except (OSError, ValueError, KeyError) as e:
        print("    USAGE ERROR: cannot read plan:", e)
        return 2
    total = shots[-1]["end"]
    gaps = [f"{x['id']}->{y['id']}" for x, y in zip(shots, shots[1:]) if abs(x["end"] - y["start"]) > 1e-6]
    print(f"    {plan['title']}: {len(shots)} shots, {total:.1f} s, {w}x{h} @ {fps} fps")
    if shots[0]["start"] != 0 or gaps:
        print(f"    FAIL: shots must cover the timeline without gaps or overlaps ({', '.join(gaps) or 'does not start at 0'})")
        return 1
    if a.bad_fades:
        for b in plan["sound"]["bed"]:
            b["fade_in"] = b["fade_out"] = 0.05
    body = {k: v for k, v in plan.items() if not k.startswith("_")}
    render_id = hashlib.sha256(json.dumps([body, RENDERER], sort_keys=True).encode()).hexdigest()[:12]
    run_dir = new_run_dir(os.path.join(a.out, render_id))
    print(f"    render id {render_id}; working folder {os.path.relpath(run_dir, ROOT)}")

    # 2. variety gate -------------------------------------------------------------
    step(2, "variety gate (plan)")
    node = tool("node")
    if not node:
        print("    USAGE ERROR: node not found")
        return 2
    code = run([node, os.path.join(GATES, "variety_gate.mjs"), a.plan, "--config", os.path.join(HERE, "variety.demo.json")])
    if code:
        print(f"    STOP: variety gate code {code}; nothing is rendered")
        return code

    # 3. synthetic sound ------------------------------------------------------------
    step(3, "sound stems (synthetic noise, generated now)")
    stems = {}
    for name in ("bed", "sfx"):
        items = plan["sound"][name]
        track = synthetic.silence(total)
        for it in items:
            synthetic.add_noise(track, it["start"], it["end"], it.get("fade_in", 0.002), it.get("fade_out", 0.002), it["level_db"], it["seed"])
        wav, js = os.path.join(run_dir, f"{name}.wav"), os.path.join(run_dir, f"{name}_items.json")
        synthetic.write_wav(wav, track)
        with open(js, "w", encoding="utf-8") as f:
            json.dump([{k: v for k, v in it.items() if k not in ("level_db", "seed")} for it in items], f, indent=1)
        stems[name] = (wav, js, track)
        print(f"    {name}.wav: {len(items)} item(s)" + "".join(f"; {it['id']} <- {it['source_on_screen']}" for it in items if "source_on_screen" in it))
    mix = [x + y for x, y in zip(stems["bed"][2], stems["sfx"][2])]
    synthetic.write_wav(os.path.join(run_dir, "mix.wav"), mix)

    # 4. fade gate ----------------------------------------------------------------
    step(4, "fade gate (sound)")
    for name, (wav, js, _) in stems.items():
        code = run([sys.executable, "-I", os.path.join(GATES, "fade_gate.py"), "--stem", wav, "--items", js])
        if code:
            print(f"    STOP: fade gate code {code} on {name}; fix the mix before any render or mux")
            return code

    # 5. consent + render -----------------------------------------------------------
    step(5, "render (needs the owner's consent)")
    if a.approve_render != render_id:
        if a.approve_render:
            print(f"    the approval given ({a.approve_render}) is for a different plan; it does not carry over")
        print(f"    WAITING FOR THE OWNER: render {render_id} = {len(shots)} shots, {total:.1f} s, {w}x{h}, "
              f"~{int(total * fps)} frames, about 10 s of CPU.")
        print(f"    To approve, the owner runs: python demo/run_demo.py --approve-render {render_id}")
        return 3
    ffmpeg, ffprobe = tool("ffmpeg"), tool("ffprobe")
    if not ffmpeg or not ffprobe:
        print("    USAGE ERROR: ffmpeg/ffprobe not found (set FFMPEG/FFPROBE or add them to PATH)")
        return 2
    picture = os.path.join(run_dir, "picture_master.mp4")
    enc = subprocess.Popen([ffmpeg, "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps),
                            "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", picture],
                           stdin=subprocess.PIPE)
    n_frames = int(round(total * fps))
    for i in range(n_frames):
        t = i / fps
        shot = next(s for s in shots if s["start"] <= t < s["end"])
        enc.stdin.write(synthetic.draw(shot, t, w, h, total))
    enc.stdin.close()
    if enc.wait():
        print("    FAILED: encoder error")
        return 1
    counted = int(subprocess.run([ffprobe, "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                                  "stream=nb_read_frames", "-of", "csv=p=0", picture], capture_output=True, text=True,
                                 stdin=subprocess.DEVNULL).stdout.strip())
    print(f"    picture master (no audio): {counted} frames, expected {n_frames}")
    if counted != n_frames:
        print("    FAILED: frame count")
        return 1

    # 6. mux with gate ----------------------------------------------------------------
    step(6, "mux with gate (re-runs the sound gates, copies video, checks frames/length/packets)")
    film = os.path.join(run_dir, "demo_film.mp4")
    code = run([sys.executable, "-I", os.path.join(GATES, "mux_with_gate.py"), picture, os.path.join(run_dir, "mix.wav"), film,
                "--check", stems["bed"][0], stems["bed"][1], "--check", stems["sfx"][0], stems["sfx"][1], "--fps", str(fps), "--ac", "1", "--ab", "96k"])
    if code:
        return code
    print(f"\nDONE: {os.path.relpath(film, ROOT)}")
    print("Not checked by this script: how it looks and sounds. That is the owner's review.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
