#!/usr/bin/env python3
"""voice_gate.py - consent gate for paid text-to-speech generation. Disabled by default.

Why it exists: narration is the only step of the studio that spends money through an external API.
The module that guards it had to make three things impossible: spending without a fresh, plan-specific
yes from the owner; spending twice on one yes (automatic retries, a second run on an old approval); and
spending when the account state is unknown (overage billing, auto top-up, missing commercial licence).

Flow
  1. dryrun   -> a plan: chunks, characters, model, endpoint, voice reference, settings, cost estimate,
                 and plan_id = hash of all of it plus a random nonce. No network, no key, no cost.
  2. the owner reads the plan and approves THAT plan_id with a character ceiling.
  3. execute  -> refuses unless every check passes, in this order:
       plan_id matches the plan's content, the script has not changed since planning,
       --approve is exactly the plan_id, --max-chars covers the plan,
       the model x endpoint pair is confirmed (or explicitly overridden by the owner),
       the plan_id has never been used, per-request / per-run / per-day limits,
       account confirmations (all literally true, dated, at most 7 days valid, no contradictions),
       the live switch LIVE_ENABLED.json exists, names this plan_id and has not expired,
       the transport is live.
     Then the plan_id is marked CONSUMED (a file in WORKDIR/consumed and the ledger) before the first request is sent, every request
     is sent at most once, and any error or incomplete response stops the run with no retry.

This repository contains NO real transport: the only transports are DisabledTransport (always refuses)
and MockTransport (for tests). There are no keys, no endpoints, no network code.

Usage
  python voice_gate.py dryrun  --script SCRIPT.md --config config.json [--kind sample|full|regen] [--chunks 2,3] --out plan.json
  python voice_gate.py show    --plan plan.json
  python voice_gate.py execute --plan plan.json --script SCRIPT.md --approve <plan_id> --max-chars N
                               --workdir WORKDIR --confirmations CONFIRMATIONS.json
Exit codes: 0 ok, 1 refused by a gate, 2 usage error. Standard library only.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys

TOOL_VERSION = "1.0.0"
COVERAGE_MIN = 0.97        # alignment must cover >= 97 % of the characters sent
CONFIRMATION_MAX_DAYS = 7
LIMITS = ("max_chars_per_request", "max_chars_per_sample", "max_chars_per_run", "max_chars_per_day")
REQUIRED_TRUE = (
    "pay_as_you_go_disabled",       # no overage billing beyond the subscription
    "auto_top_up_disabled",         # no automatic credit purchase
    "usage_based_billing_disabled", # no legacy usage-based extras
    "api_key_scoped",               # the key can only do text-to-speech
    "commercial_license_plan",      # the plan grants commercial use of the audio
    "commercial_license_voice",     # the voice may be used commercially
)


class GateError(Exception):
    """A refusal. Nothing was spent."""


class LiveDisabled(GateError):
    """The live switch or the transport is off."""


# ------------------------------------------------------------------ helpers
def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_text(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def utc_now():
    return dt.datetime.now(dt.timezone.utc)


def parse_time(value, field):
    try:
        t = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        raise GateError(f"{field}: not an ISO date/time: {value!r}")
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def filled(value):
    """True only for real text: null, false, 0 and spaces are not a signature."""
    return isinstance(value, str) and bool(value.strip())


def redact(text):
    """Remove anything that looks like a credential before it reaches a log or an error file."""
    text = str(text)
    for name in ("VOICE_API_KEY",):
        v = os.environ.get(name)
        if v:
            text = text.replace(v, "[REDACTED]")
    return re.sub(r"[A-Za-z0-9_\-]{32,}", "[REDACTED]", text)


def write_new(path, data, binary=False):
    """Write a file that must not exist yet (never overwrite)."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "xb" if binary else "x", **({} if binary else {"encoding": "utf-8"})) as f:
        f.write(data)


def append_jsonl(path, record):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(canonical(record) + "\n")


# ------------------------------------------------------------------ text
def split_chunks(text, max_chars):
    """Pack paragraphs into chunks <= max_chars; split an oversized paragraph at sentence ends."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    pieces = []
    for p in paragraphs:
        if len(p) <= max_chars:
            pieces.append(p)
            continue
        for s in re.split(r"(?<=[.!?])\s+", p):
            if len(s) > max_chars:
                raise GateError(f"a sentence of {len(s)} characters exceeds the per-request limit {max_chars}")
            pieces.append(s)
    chunks, cur = [], ""
    for p in pieces:
        joined = f"{cur}\n\n{p}" if cur else p
        if len(joined) <= max_chars:
            cur = joined
        else:
            chunks.append(cur)
            cur = p
    if cur:
        chunks.append(cur)
    if not chunks:
        raise GateError("the script is empty")
    return chunks


# ------------------------------------------------------------------ plan
def compute_plan_id(plan):
    body = {k: v for k, v in plan.items() if k != "plan_id"}
    return sha256_text(canonical(body))[:16]


def check_compat(config, model, endpoint):
    if [model, endpoint] in config.get("confirmed_pairs", []):
        return "confirmed"
    for o in config.get("compat_overrides", []):
        if o.get("model") == model and o.get("endpoint") == endpoint and filled(o.get("approved_by")) and filled(o.get("reason")):
            return "override"
    raise GateError(f"model {model!r} with endpoint {endpoint!r} is not confirmed by the provider's documentation; "
                    "refused unless the owner adds a compat_overrides entry (model, endpoint, reason, approved_by)")


def check_limit_values(limits):
    """Every limit must be a whole number above 0. NaN, text and true/false would switch the limit off."""
    for k in LIMITS:
        v = limits.get(k) if isinstance(limits, dict) else None
        if isinstance(v, bool) or not isinstance(v, int) or v <= 0:
            raise GateError(f"limits.{k} must be a whole number above 0, got {v!r}")


def make_plan(script_text, config, kind="full", chunk_ids=None, nonce=None):
    for k in ("model", "endpoint", "voice_ref", "settings", "limits", "credits_per_char"):
        if k not in config:
            raise GateError(f"config is missing {k!r}")
    if kind not in ("sample", "full", "regen"):
        raise GateError("kind must be sample, full or regen")
    price = config["credits_per_char"]
    if isinstance(price, bool) or not isinstance(price, (int, float)) or not price > 0:   # NaN is refused too
        raise GateError("credits_per_char must be a number above 0, otherwise the estimate means nothing")
    limits = config["limits"]
    check_limit_values(limits)
    compat = check_compat(config, config["model"], config["endpoint"])
    texts = split_chunks(script_text, limits["max_chars_per_request"])
    numbered = list(enumerate(texts, 1))
    if kind == "sample":
        chunk_ids = chunk_ids or [1]
        if len(chunk_ids) != 1:
            raise GateError("a sample is exactly one chunk")
    if kind == "regen" and not chunk_ids:
        raise GateError("regen needs --chunks")
    if chunk_ids:
        if len(set(chunk_ids)) != len(chunk_ids):
            raise GateError(f"the same chunk is listed twice: {chunk_ids}; it would be paid for twice")
        bad = [n for n in chunk_ids if n < 1 or n > len(texts)]
        if bad:
            raise GateError(f"no such chunk(s): {bad}")
        numbered = [(n, texts[n - 1]) for n in chunk_ids]
    plan = {
        "tool_version": TOOL_VERSION, "kind": kind, "model": config["model"], "endpoint": config["endpoint"],
        "compat": compat, "voice_ref": config["voice_ref"], "settings": config["settings"],
        "script_sha256": sha256_text(script_text), "limits": limits,
        "chunks": [{"n": n, "chars": len(t), "sha256": sha256_text(t)} for n, t in numbered],
        "total_chars": sum(len(t) for _, t in numbered), "nonce": nonce or os.urandom(8).hex(),
    }
    plan["estimate"] = {"credits": round(plan["total_chars"] * float(config["credits_per_char"]), 1),
                        "basis": "characters x credits_per_char from the config (an estimate, not a quote)"}
    plan["plan_id"] = compute_plan_id(plan)   # last, so that it covers everything above, the estimate too
    return plan


def verify_plan(plan, script_text):
    if compute_plan_id(plan) != plan.get("plan_id"):
        raise GateError("plan_id does not match the plan's content (the plan file was changed)")
    if sha256_text(script_text) != plan["script_sha256"]:
        raise GateError("the script changed after planning: make a new plan and ask again")
    check_limit_values(plan["limits"])
    texts = split_chunks(script_text, plan["limits"]["max_chars_per_request"])
    for c in plan["chunks"]:
        if c["n"] > len(texts) or sha256_text(texts[c["n"] - 1]) != c["sha256"]:
            raise GateError(f"chunk {c['n']} no longer matches the plan")
    return texts


# ------------------------------------------------------------------ ledger and limits
def ledger_events(workdir):
    p = os.path.join(workdir, "LEDGER.jsonl")
    if not os.path.isfile(p):
        return []
    with open(p, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def check_limits(plan, workdir, now):
    lim = plan["limits"]
    if any(c["chars"] > lim["max_chars_per_request"] for c in plan["chunks"]):
        raise GateError("a chunk exceeds the per-request limit")
    run_cap = lim["max_chars_per_sample"] if plan["kind"] == "sample" else lim["max_chars_per_run"]
    if plan["total_chars"] > run_cap:
        raise GateError(f"plan has {plan['total_chars']} characters, limit for a {plan['kind']} is {run_cap}")
    today = now.date().isoformat()
    # "sending" is written before every request, so a request that failed counts too: the provider may have
    # charged for it. "sent" repeats the same characters after a success and is not added again.
    spent = sum(e.get("chars", 0) for e in ledger_events(workdir) if e.get("event") == "sending" and str(e.get("ts", "")).startswith(today))
    if spent + plan["total_chars"] > lim["max_chars_per_day"]:
        raise GateError(f"daily limit: {spent} characters already sent or attempted today, plan adds {plan['total_chars']}, limit {lim['max_chars_per_day']}")


# ------------------------------------------------------------------ account confirmations (fail closed)
def check_confirmations(conf, plan, now):
    if not isinstance(conf, dict):
        raise GateError("confirmations missing")
    for k in REQUIRED_TRUE:
        if conf.get(k) is not True:
            raise GateError(f"confirmation {k!r} is not literally true (missing, false or ambiguous)")
    tier = conf.get("plan_tier")
    if not filled(tier) or any(word in tier.lower() for word in ("free", "trial", "unknown")):
        raise GateError("plan_tier is missing, unknown, free or trial: only a paid plan can be used")
    confirmed, valid = parse_time(conf.get("confirmed_at"), "confirmed_at"), parse_time(conf.get("valid_until"), "valid_until")
    if confirmed > now:
        raise GateError("confirmed_at is in the future")
    if valid < now:
        raise GateError("confirmations expired: confirm the account state again")
    if valid - confirmed > dt.timedelta(days=CONFIRMATION_MAX_DAYS):
        raise GateError(f"confirmations may be valid for at most {CONFIRMATION_MAX_DAYS} days")
    for k in ("approved_models", "approved_voice_refs", "approved_script_sha256"):
        if not isinstance(conf.get(k), list):
            raise GateError(f"{k} must be a list")
    if plan["model"] not in conf.get("approved_models", []):
        raise GateError("the plan's model is not in approved_models")
    if plan["voice_ref"] not in conf.get("approved_voice_refs", []):
        raise GateError("the plan's voice is not in approved_voice_refs")
    if conf.get("approved_settings") != plan["settings"]:
        raise GateError("voice settings differ from approved_settings")
    if plan["script_sha256"] not in conf.get("approved_script_sha256", []):
        raise GateError("the script hash is not in approved_script_sha256")
    need = plan["estimate"]["credits"]
    for k in ("available_credits", "api_key_credit_limit"):
        v = conf.get(k)
        if not isinstance(v, (int, float)) or isinstance(v, bool):
            raise GateError(f"{k} must be a number")
        if not v >= need:   # written this way so that NaN is refused too
            raise GateError(f"{k} = {v} does not cover the estimate of {need} credits")


def check_live_switch(workdir, plan, now):
    p = os.path.join(workdir, "LIVE_ENABLED.json")
    if not os.path.isfile(p):
        raise LiveDisabled("live generation is disabled (no LIVE_ENABLED.json; only the owner creates it)")
    try:
        with open(p, encoding="utf-8") as f:
            sw = json.load(f)
    except ValueError:
        raise LiveDisabled("LIVE_ENABLED.json is not valid JSON")
    if sw.get("plan_id") != plan["plan_id"]:
        raise LiveDisabled("LIVE_ENABLED.json was issued for a different plan_id")
    if not filled(sw.get("enabled_by")):
        raise LiveDisabled("LIVE_ENABLED.json does not say who enabled it")
    if parse_time(sw.get("expires"), "expires") < now:
        raise LiveDisabled("LIVE_ENABLED.json has expired")


# ------------------------------------------------------------------ transports
class DisabledTransport:
    """The only transport outside tests. It never sends anything."""
    live = False

    def send(self, request):
        raise LiveDisabled("no real transport is included in this repository")


class MockTransport:
    """Test double. `fail_on` = chunk number that raises; `incomplete_on` = chunk number with partial alignment."""
    live = True

    def __init__(self, fail_on=None, incomplete_on=None, error_text="HTTP 500"):
        self.calls, self.fail_on, self.incomplete_on, self.error_text = [], fail_on, incomplete_on, error_text

    def send(self, request):
        self.calls.append(request)
        n = request["chunk"]
        if n == self.fail_on:
            raise RuntimeError(self.error_text)
        covered = len(request["text"]) // 2 if n == self.incomplete_on else len(request["text"])
        return {"audio": b"FAKEAUDIO" * 10, "alignment": {"characters": list(request["text"][:covered])}}


# ------------------------------------------------------------------ execute
def execute(plan, script_text, approve, max_chars, workdir, confirmations, transport, now=None):
    now = now or utc_now()
    texts = verify_plan(plan, script_text)
    if approve != plan["plan_id"]:
        raise GateError(f"NO CONSENT: --approve must be exactly the plan_id ({plan['plan_id']})")
    if not isinstance(max_chars, int) or max_chars < plan["total_chars"]:
        raise GateError(f"--max-chars {max_chars} does not cover the plan's {plan['total_chars']} characters")
    if plan.get("compat") not in ("confirmed", "override"):
        raise GateError("the plan has no confirmed model x endpoint pair")
    if any(e.get("event") == "plan_consumed" and e.get("plan_id") == plan["plan_id"] for e in ledger_events(workdir)):
        raise GateError("this plan_id was already used: every generation needs a new plan and a new approval")
    check_limits(plan, workdir, now)
    check_confirmations(confirmations, plan, now)
    check_live_switch(workdir, plan, now)
    if not getattr(transport, "live", False):
        raise LiveDisabled("the transport is not live")

    ledger = os.path.join(workdir, "LEDGER.jsonl")
    ts = now.strftime("%Y%m%dT%H%M%SZ")
    run_dir = os.path.join(workdir, "runs", f"run_{ts}_{plan['plan_id'][:8]}_{plan['kind']}")
    if os.path.exists(run_dir):
        raise GateError(f"run folder already exists: {run_dir}")
    # point of no return: the approval is used up BEFORE anything is sent. Creating the file is a single step
    # for the system, so of two runs started at the same moment only one gets through.
    try:
        write_new(os.path.join(workdir, "consumed", plan["plan_id"]), now.isoformat())
    except FileExistsError:
        raise GateError("this plan_id was already used: every generation needs a new plan and a new approval")
    append_jsonl(ledger, {"event": "plan_consumed", "plan_id": plan["plan_id"], "ts": now.isoformat(), "max_chars": max_chars})
    write_new(os.path.join(run_dir, "plan.json"), json.dumps(plan, indent=1, ensure_ascii=False))
    for c in plan["chunks"]:
        n, text = c["n"], texts[c["n"] - 1]
        request = {"chunk": n, "text": text, "model": plan["model"], "endpoint": plan["endpoint"],
                   "voice_ref": plan["voice_ref"], "settings": plan["settings"]}
        append_jsonl(ledger, {"event": "sending", "plan_id": plan["plan_id"], "chunk": n, "chars": len(text), "ts": now.isoformat()})
        try:
            resp = transport.send(request)   # sent once; there is no retry loop anywhere
        except LiveDisabled:
            raise
        except Exception as e:
            msg = redact(e)
            write_new(os.path.join(run_dir, f"chunk_{n:02d}.error.json"), json.dumps({"chunk": n, "error": msg}))
            append_jsonl(ledger, {"event": "error", "plan_id": plan["plan_id"], "chunk": n, "error": msg, "ts": now.isoformat()})
            raise GateError(f"STOP: chunk {n} failed ({msg}); no retry - report to the owner")
        chars = len((resp.get("alignment") or {}).get("characters") or [])
        if not resp.get("audio") or chars < COVERAGE_MIN * len(text):
            write_new(os.path.join(run_dir, f"chunk_{n:02d}.incomplete.json"),
                      json.dumps({"chunk": n, "audio_bytes": len(resp.get("audio") or b""), "aligned_chars": chars, "sent_chars": len(text)}))
            append_jsonl(ledger, {"event": "incomplete", "plan_id": plan["plan_id"], "chunk": n, "ts": now.isoformat()})
            raise GateError(f"STOP: chunk {n} came back incomplete ({chars}/{len(text)} characters aligned); no retry")
        write_new(os.path.join(run_dir, f"chunk_{n:02d}.audio"), resp["audio"], binary=True)
        write_new(os.path.join(run_dir, f"chunk_{n:02d}.alignment.json"), json.dumps(resp["alignment"], ensure_ascii=False))
        append_jsonl(ledger, {"event": "sent", "plan_id": plan["plan_id"], "chunk": n, "chars": len(text), "ts": now.isoformat()})
    write_new(os.path.join(run_dir, "manifest.json"), json.dumps({
        "plan_id": plan["plan_id"], "kind": plan["kind"], "chunks": [c["n"] for c in plan["chunks"]],
        "files": sorted(os.listdir(run_dir)), "tool_version": TOOL_VERSION}, indent=1))
    return run_dir


# ------------------------------------------------------------------ CLI
def _load(path, what):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return f.read() if what == "script" else json.load(f)
    except (OSError, ValueError) as e:
        raise FileNotFoundError(f"cannot read {what} {path}: {e}")


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Consent gate for paid text-to-speech (disabled by default).")
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("dryrun")
    d.add_argument("--script", required=True)
    d.add_argument("--config", required=True)
    d.add_argument("--kind", default="full", choices=("sample", "full", "regen"))
    d.add_argument("--chunks", help="comma-separated chunk numbers (sample/regen)")
    d.add_argument("--out", required=True)
    s = sub.add_parser("show")
    s.add_argument("--plan", required=True)
    e = sub.add_parser("execute")
    for a in ("--plan", "--script", "--approve", "--workdir", "--confirmations"):
        e.add_argument(a, required=True)
    e.add_argument("--max-chars", type=int, required=True)
    a = p.parse_args(argv)
    try:
        if a.cmd == "dryrun":
            if os.path.exists(a.out):
                print("USAGE ERROR: plan file exists, not overwriting:", a.out)
                return 2
            ids = [int(x) for x in a.chunks.split(",")] if a.chunks else None
            plan = make_plan(_load(a.script, "script"), _load(a.config, "config"), a.kind, ids)
            write_new(a.out, json.dumps(plan, indent=1, ensure_ascii=False))
            a.plan = a.out
        plan = _load(a.plan, "plan")
        if a.cmd in ("dryrun", "show"):
            print(f"plan_id     : {plan['plan_id']}  ({plan['kind']}, {len(plan['chunks'])} chunk(s), {plan['total_chars']} characters)")
            print(f"model       : {plan['model']} via {plan['endpoint']} ({plan['compat']})")
            print(f"voice       : {plan['voice_ref']}  settings {canonical(plan['settings'])}")
            print(f"estimate    : {plan['estimate']['credits']} credits ({plan['estimate']['basis']})")
            print(f"to approve, the OWNER writes: APPROVE {plan['plan_id']} max-chars {plan['total_chars']}")
            print("nothing was sent; no key was read")
            return 0
        run_dir = execute(plan, _load(a.script, "script"), a.approve, a.max_chars, a.workdir,
                          _load(a.confirmations, "confirmations"), DisabledTransport())
        print("DONE:", run_dir)
        return 0
    except FileNotFoundError as err:
        print("USAGE ERROR:", err)
        return 2
    except LiveDisabled as err:
        print("REFUSED (live disabled):", err)
        return 1
    except GateError as err:
        print("REFUSED:", err)
        return 1


if __name__ == "__main__":
    sys.exit(main())
