"""Tests for voice_gate.py. Offline: only MockTransport and DisabledTransport, no keys, no network."""
import copy
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
ROOT = os.path.dirname(PKG)
sys.path.insert(0, PKG)
import voice_gate as vg  # noqa: E402

NOW = dt.datetime(2026, 3, 10, 12, 0, tzinfo=dt.timezone.utc)
SCRIPT = ("The relief boat left the harbour at dawn. The keeper had not been heard from for eleven days.\n\n"
          "Three men rowed against the swell. Nobody spoke.\n\n"
          "On the rock, the lamp was dark. The door of the tower stood open.")
with open(os.path.join(PKG, "config.example.json"), encoding="utf-8") as f:
    CONFIG = json.load(f)
CONFIG = dict(CONFIG, limits=dict(CONFIG["limits"], max_chars_per_request=120))


def good_confirmations(plan):
    return {k: True for k in vg.REQUIRED_TRUE} | {
        "plan_tier": "creator", "available_credits": 10000, "api_key_credit_limit": 5000,
        "approved_models": [plan["model"]], "approved_voice_refs": [plan["voice_ref"]],
        "approved_settings": plan["settings"], "approved_script_sha256": [plan["script_sha256"]],
        "confirmed_at": "2026-03-09T09:00:00Z", "valid_until": "2026-03-14T09:00:00Z", "confirmed_by": "owner"}


class VoiceGateTest(unittest.TestCase):
    def setUp(self):
        os.makedirs(os.path.join(ROOT, ".tmp_tests"), exist_ok=True)
        self._tmp = tempfile.TemporaryDirectory(dir=os.path.join(ROOT, ".tmp_tests"))
        self.work = self._tmp.name
        self.plan = vg.make_plan(SCRIPT, CONFIG, "full", nonce="0001")
        self.conf = good_confirmations(self.plan)

    def tearDown(self):
        self._tmp.cleanup()

    def enable_live(self, plan_id=None, expires="2026-03-10T18:00:00Z", enabled_by="owner"):
        with open(os.path.join(self.work, "LIVE_ENABLED.json"), "w", encoding="utf-8") as f:
            json.dump({"plan_id": plan_id or self.plan["plan_id"], "enabled_by": enabled_by, "expires": expires}, f)

    def run_exec(self, transport=None, plan=None, script=SCRIPT, approve=None, max_chars=None, conf=None):
        plan = plan or self.plan
        return vg.execute(plan, script, plan["plan_id"] if approve is None else approve,
                          plan["total_chars"] if max_chars is None else max_chars, self.work,
                          self.conf if conf is None else conf, transport or vg.MockTransport(), now=NOW)

    def ledger(self):
        return vg.ledger_events(self.work)

    # ---- planning
    def test_plan_id_is_stable_and_bound_to_the_text(self):
        again = vg.make_plan(SCRIPT, CONFIG, "full", nonce="0001")
        other = vg.make_plan(SCRIPT + " Extra.", CONFIG, "full", nonce="0001")
        self.assertEqual(again["plan_id"], self.plan["plan_id"])
        self.assertNotEqual(other["plan_id"], self.plan["plan_id"])
        self.assertTrue(all(c["chars"] <= 120 for c in self.plan["chunks"]))

    def test_unconfirmed_model_endpoint_pair_is_refused(self):
        with self.assertRaises(vg.GateError):
            vg.make_plan(SCRIPT, dict(CONFIG, endpoint="dialogue"), "full")

    def test_owner_override_is_allowed_and_recorded(self):
        cfg = dict(CONFIG, endpoint="dialogue", compat_overrides=[
            {"model": CONFIG["model"], "endpoint": "dialogue", "reason": "one-request test", "approved_by": "owner"}])
        self.assertEqual(vg.make_plan(SCRIPT, cfg, "full")["compat"], "override")

    def test_sentence_longer_than_request_limit_is_refused(self):
        with self.assertRaises(vg.GateError):
            vg.make_plan("word " * 60, CONFIG, "full")

    def test_sample_is_one_chunk(self):
        self.assertEqual(len(vg.make_plan(SCRIPT, CONFIG, "sample")["chunks"]), 1)
        with self.assertRaises(vg.GateError):
            vg.make_plan(SCRIPT, CONFIG, "sample", chunk_ids=[1, 2])

    # ---- consent
    def test_wrong_approval_is_refused_and_nothing_is_sent(self):
        self.enable_live()
        t = vg.MockTransport()
        with self.assertRaisesRegex(vg.GateError, "NO CONSENT"):
            self.run_exec(t, approve="yes, go ahead")
        self.assertEqual(t.calls, [])
        self.assertEqual(self.ledger(), [])

    def test_tampered_plan_is_refused(self):
        self.enable_live()
        bad = copy.deepcopy(self.plan)
        bad["total_chars"] = 1
        with self.assertRaisesRegex(vg.GateError, "changed"):
            self.run_exec(plan=bad, max_chars=10_000)

    def test_changed_estimate_is_refused(self):
        self.enable_live()
        for credits in (0, float("nan")):
            bad = copy.deepcopy(self.plan)
            bad["estimate"]["credits"] = credits
            with self.assertRaisesRegex(vg.GateError, "changed"):
                self.run_exec(plan=bad, conf=dict(self.conf, api_key_credit_limit=10))
        self.assertEqual(self.ledger(), [])

    def test_script_changed_after_planning_is_refused(self):
        self.enable_live()
        with self.assertRaisesRegex(vg.GateError, "script changed"):
            self.run_exec(script=SCRIPT.replace("eleven", "twelve"))

    def test_character_ceiling_below_plan_is_refused(self):
        self.enable_live()
        with self.assertRaisesRegex(vg.GateError, "max-chars"):
            self.run_exec(max_chars=self.plan["total_chars"] - 1)

    # ---- account confirmations (fail closed)
    def assertConfRefused(self, **change):
        self.enable_live()
        conf = dict(self.conf, **change)
        with self.assertRaises(vg.GateError):
            self.run_exec(conf=conf)
        self.assertEqual(self.ledger(), [])

    def test_missing_confirmation_is_refused(self):
        conf = dict(self.conf)
        del conf["auto_top_up_disabled"]
        self.enable_live()
        with self.assertRaisesRegex(vg.GateError, "auto_top_up_disabled"):
            self.run_exec(conf=conf)

    def test_ambiguous_confirmation_is_refused(self):
        self.assertConfRefused(pay_as_you_go_disabled="yes")

    def test_free_tier_is_refused(self):
        self.assertConfRefused(plan_tier="free")

    def test_expired_confirmations_are_refused(self):
        self.assertConfRefused(valid_until="2026-03-10T11:00:00Z")

    def test_confirmations_valid_too_long_are_refused(self):
        self.assertConfRefused(valid_until="2026-03-20T09:00:00Z")

    def test_insufficient_key_limit_is_refused(self):
        self.assertConfRefused(api_key_credit_limit=10)

    def test_nan_credits_are_refused(self):
        # NaN is not smaller than anything, so a plain "less than" check would let it through
        self.assertConfRefused(available_credits=float("nan"))
        self.assertConfRefused(api_key_credit_limit=float("nan"))

    def test_unapproved_voice_is_refused(self):
        self.assertConfRefused(approved_voice_refs=["someone-else"])

    def test_example_confirmations_file_fails_closed(self):
        with open(os.path.join(PKG, "confirmations.example.json"), encoding="utf-8") as f:
            self.assertConfRefused(**json.load(f))

    # ---- live switch and transport
    def test_disabled_by_default(self):
        with self.assertRaisesRegex(vg.LiveDisabled, "no LIVE_ENABLED"):
            self.run_exec()
        self.assertEqual(self.ledger(), [])

    def test_live_switch_for_another_plan_is_refused(self):
        self.enable_live(plan_id="0" * 16)
        with self.assertRaises(vg.LiveDisabled):
            self.run_exec()

    def test_expired_live_switch_is_refused(self):
        self.enable_live(expires="2026-03-10T11:59:00Z")
        with self.assertRaises(vg.LiveDisabled):
            self.run_exec()

    def test_disabled_transport_never_sends_and_never_consumes(self):
        self.enable_live()
        with self.assertRaises(vg.LiveDisabled):
            self.run_exec(vg.DisabledTransport())
        self.assertEqual(self.ledger(), [])

    # ---- one approval, one run, no retries
    def test_approved_run_writes_files_and_consumes_the_approval(self):
        self.enable_live()
        t = vg.MockTransport()
        run_dir = self.run_exec(t)
        self.assertEqual(len(t.calls), len(self.plan["chunks"]))
        self.assertTrue(os.path.isfile(os.path.join(run_dir, "manifest.json")))
        events = [e["event"] for e in self.ledger()]
        self.assertEqual(events[0], "plan_consumed")
        self.assertEqual(events.count("sent"), len(self.plan["chunks"]))
        with self.assertRaisesRegex(vg.GateError, "already used"):
            self.run_exec(vg.MockTransport())

    def test_error_stops_without_retry_and_redacts(self):
        self.enable_live()
        fake_key = "k" * 40
        t = vg.MockTransport(fail_on=2, error_text=f"HTTP 500 for key {fake_key}")
        with self.assertRaisesRegex(vg.GateError, "STOP: chunk 2"):
            self.run_exec(t)
        self.assertEqual([c["chunk"] for c in t.calls], [1, 2])     # chunk 2 sent once, chunk 3 never
        runs = os.path.join(self.work, "runs")
        run_dir = os.path.join(runs, os.listdir(runs)[0])
        with open(os.path.join(run_dir, "chunk_02.error.json"), encoding="utf-8") as f:
            text = f.read()
        self.assertNotIn(fake_key, text)
        self.assertIn("[REDACTED]", text)
        with self.assertRaisesRegex(vg.GateError, "already used"):   # a retry needs a new plan and approval
            self.run_exec(vg.MockTransport())

    def test_incomplete_response_stops(self):
        self.enable_live()
        with self.assertRaisesRegex(vg.GateError, "incomplete"):
            self.run_exec(vg.MockTransport(incomplete_on=1))

    def test_daily_limit(self):
        self.enable_live()
        self.run_exec()
        cfg = dict(CONFIG, limits=dict(CONFIG["limits"], max_chars_per_day=self.plan["total_chars"] + 10))
        plan2 = vg.make_plan(SCRIPT, cfg, "full", nonce="0002")
        self.enable_live(plan_id=plan2["plan_id"])
        with self.assertRaisesRegex(vg.GateError, "daily limit"):
            self.run_exec(plan=plan2, conf=good_confirmations(plan2))

    def daily_limit_after(self, transport, spare):
        """Run the plan once, then try a second plan with `spare` characters left over what the first one sent."""
        self.enable_live()
        try:
            self.run_exec(transport)
        except vg.GateError:
            pass
        attempted = sum(len(c["text"]) for c in transport.calls)
        cfg = dict(CONFIG, limits=dict(CONFIG["limits"], max_chars_per_day=attempted + self.plan["total_chars"] + spare))
        plan2 = vg.make_plan(SCRIPT, cfg, "full", nonce="0002")
        self.enable_live(plan_id=plan2["plan_id"])
        return self.run_exec(plan=plan2, conf=good_confirmations(plan2))

    def test_failed_request_counts_towards_the_daily_limit(self):
        # the provider may have charged for a request that ended with an error
        with self.assertRaisesRegex(vg.GateError, "daily limit"):
            self.daily_limit_after(vg.MockTransport(fail_on=1), spare=-1)

    def test_a_request_is_counted_once_in_the_daily_limit(self):
        self.assertTrue(os.path.isdir(self.daily_limit_after(vg.MockTransport(), spare=0)))

    def test_same_chunk_twice_is_refused(self):
        with self.assertRaises(vg.GateError):
            vg.make_plan(SCRIPT, CONFIG, "regen", chunk_ids=[2, 2])

    def test_price_must_be_above_zero(self):
        for price in (0, -1, None, float("nan")):
            with self.subTest(price), self.assertRaises(vg.GateError):
                vg.make_plan(SCRIPT, dict(CONFIG, credits_per_char=price), "full")

    def test_null_is_not_an_answer(self):
        for tier in (None, "Free plan"):
            with self.subTest(tier):
                self.assertConfRefused(plan_tier=tier)
        self.assertConfRefused(approved_voice_refs="not " + self.plan["voice_ref"])
        with open(os.path.join(self.work, "LIVE_ENABLED.json"), "w", encoding="utf-8") as f:
            json.dump({"plan_id": self.plan["plan_id"], "enabled_by": None, "expires": "2026-03-10T18:00:00Z"}, f)
        with self.assertRaises(vg.LiveDisabled):
            self.run_exec()
        with self.assertRaises(vg.GateError):
            vg.make_plan(SCRIPT, dict(CONFIG, endpoint="d", compat_overrides=[
                {"model": CONFIG["model"], "endpoint": "d", "reason": None, "approved_by": None}]), "full")

    def test_trial_tier_is_refused(self):
        for tier in ("trial", "Trial plan"):
            with self.subTest(tier):
                self.assertConfRefused(plan_tier=tier)

    def test_limits_must_be_whole_numbers_above_zero(self):
        for key in ("max_chars_per_request", "max_chars_per_sample", "max_chars_per_run", "max_chars_per_day"):
            for value in (float("nan"), float("inf"), "60000", True, False, None, 0, -1):
                limits = dict(CONFIG["limits"], **{key: value})
                with self.subTest(key=key, value=value), self.assertRaisesRegex(vg.GateError, key):
                    vg.make_plan(SCRIPT, dict(CONFIG, limits=limits), "full")
        # a plan file edited by hand, with its plan_id computed again, is refused before anything is sent
        plan = dict(self.plan, limits=dict(self.plan["limits"], max_chars_per_day=float("nan")))
        plan["plan_id"] = vg.compute_plan_id(plan)
        self.enable_live(plan_id=plan["plan_id"])
        t = vg.MockTransport()
        with self.assertRaisesRegex(vg.GateError, "max_chars_per_day"):
            self.run_exec(t, plan=plan, conf=good_confirmations(plan))
        self.assertEqual(t.calls, [])

    def test_approval_used_by_a_parallel_run_is_refused(self):
        self.enable_live()
        self.run_exec()
        os.remove(os.path.join(self.work, "LEDGER.jsonl"))     # what a run that read the ledger a moment earlier would see
        t = vg.MockTransport()
        with self.assertRaisesRegex(vg.GateError, "already used"):
            vg.execute(self.plan, SCRIPT, self.plan["plan_id"], 10_000, self.work, self.conf, t, now=NOW + dt.timedelta(seconds=1))
        self.assertEqual(t.calls, [])

    # ---- command line
    def test_cli_dryrun_then_execute_is_refused(self):
        script = os.path.join(self.work, "script.md")
        with open(script, "w", encoding="utf-8") as f:
            f.write(SCRIPT)
        cfg = os.path.join(PKG, "config.example.json")
        plan = os.path.join(self.work, "plan.json")
        cli = [sys.executable, "-I", os.path.join(PKG, "voice_gate.py")]
        r = subprocess.run(cli + ["dryrun", "--script", script, "--config", cfg, "--out", plan], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("nothing was sent", r.stdout)
        with open(plan, encoding="utf-8") as f:
            p = json.load(f)
        r = subprocess.run(cli + ["dryrun", "--script", script, "--config", cfg, "--out", plan], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)  # never overwrites a plan
        conf = os.path.join(self.work, "conf.json")
        with open(conf, "w", encoding="utf-8") as f:
            now = dt.datetime.now(dt.timezone.utc)
            json.dump(good_confirmations(p) | {"confirmed_at": (now - dt.timedelta(hours=1)).isoformat(),
                                               "valid_until": (now + dt.timedelta(days=1)).isoformat()}, f)
        # everything is approved and confirmed, yet the shipped CLI refuses: no live switch, no real transport
        r = subprocess.run(cli + ["execute", "--plan", plan, "--script", script, "--approve", p["plan_id"],
                                  "--max-chars", str(p["total_chars"]), "--workdir", self.work, "--confirmations", conf],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("REFUSED (live disabled)", r.stdout)
        with open(os.path.join(self.work, "LIVE_ENABLED.json"), "w", encoding="utf-8") as f:
            json.dump({"plan_id": p["plan_id"], "enabled_by": "owner", "expires": (now + dt.timedelta(hours=1)).isoformat()}, f)
        r = subprocess.run(cli + ["execute", "--plan", plan, "--script", script, "--approve", p["plan_id"],
                                  "--max-chars", str(p["total_chars"]), "--workdir", self.work, "--confirmations", conf],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("transport is not live", r.stdout)
        self.assertEqual(vg.ledger_events(self.work), [])   # nothing consumed, nothing sent
        r = subprocess.run(cli + ["execute", "--plan", plan], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
