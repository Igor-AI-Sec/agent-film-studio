#!/usr/bin/env python3
"""Runs every test in the repository on synthetic data.

  python run_tests.py                 # gate tests + voice gate tests + demo flow up to the consent stop
  python run_tests.py --with-render   # also renders the tiny demo clip (needs FFmpeg; ~10 s of CPU)

No network, no keys, no render engines. Temporary files go to .tmp_tests/ (ignored by git).
Exit code 0 only if everything passed.
"""
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
PY = [sys.executable, "-B", "-I"]


def run(name, cmd, expect=0):
    print(f"\n=== {name} ===", flush=True)
    r = subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL)
    ok = r.returncode == expect
    print(f"--- {name}: exit {r.returncode} (expected {expect}) {'OK' if ok else 'FAILED'}")
    return ok


def demo_render_id():
    r = subprocess.run(PY + ["demo/run_demo.py"], cwd=ROOT, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    marker = "--approve-render "
    line = next((ln for ln in r.stdout.splitlines() if marker in ln), "")
    return line.split(marker)[-1].strip()


def main():
    node = os.environ.get("NODE") or shutil.which("node")
    results = [
        run("fade gate + mux gate", PY + ["-m", "unittest", "discover", "-s", "gates/tests", "-v"]),
        run("voice gate", PY + ["-m", "unittest", "discover", "-s", "voice_gate/tests", "-v"]),
    ]
    if node:
        results.append(run("variety gate", [node, "gates/tests/test_variety_gate.mjs"]))
        results.append(run("demo: good plan stops at the consent step", PY + ["demo/run_demo.py"], expect=3))
        results.append(run("demo: monotonous plan is blocked", PY + ["demo/run_demo.py", "--plan", "demo/plan_bad.json"], expect=1))
        results.append(run("demo: hard-cut bed is blocked", PY + ["demo/run_demo.py", "--bad-fades"], expect=1))
        if "--with-render" in sys.argv:
            rid = demo_render_id()
            results.append(run("demo: approved render + mux", PY + ["demo/run_demo.py", "--approve-render", rid]))
    else:
        print("\nnode not found: variety gate and demo tests skipped")
        results.append(False)
    print(f"\n{sum(results)}/{len(results)} test groups passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
