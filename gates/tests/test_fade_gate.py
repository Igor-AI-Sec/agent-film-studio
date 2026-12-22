"""Black-box tests for fade_gate.py on synthetic audio: the gate is run as a subprocess and judged by its exit code."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

import synth

GATE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fade_gate.py")


def run_gate(*args):
    r = subprocess.run([sys.executable, "-I", GATE, *args], capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout + r.stderr


class FadeGateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.makedirs(synth.TMP_ROOT, exist_ok=True)
        cls._tmp = tempfile.TemporaryDirectory(dir=synth.TMP_ROOT)
        d = cls.dir = cls._tmp.name
        # background bed with 1.5 s fades, and the same bed with 0.05 s hard cuts
        cls.good = synth.write_wav(os.path.join(d, "bed_good.wav"), synth.add_noise(synth.track(8), 1.0, 7.0, 1.5, 1.5, -30))
        cls.hard = synth.write_wav(os.path.join(d, "bed_hard.wav"), synth.add_noise(synth.track(8), 1.0, 7.0, 0.05, 0.05, -30))
        # the good bed again at 44.1 kHz, starting later, to prove the sample rate is honoured
        cls.good441 = synth.write_wav(os.path.join(d, "bed_44k.wav"),
                                      synth.add_noise(synth.track(12, 44100), 4.0, 10.0, 1.5, 1.5, -30, sr=44100), 44100)
        # a continuous wind effect with 0.4 s fades, and two narration tracks
        cls.wind = synth.write_wav(os.path.join(d, "wind.wav"), synth.add_noise(synth.track(6), 1.0, 4.5, 0.4, 0.4, -24, seed=7))
        cls.voice_stops = synth.write_wav(os.path.join(d, "voice_stops.wav"), synth.add_tone(synth.track(6), 0.0, 3.0))
        cls.voice_runs = synth.write_wav(os.path.join(d, "voice_runs.wav"), synth.add_tone(synth.track(6), 0.0, 6.0))
        # a 2 s effect (needs a character) with a sharp tick before it
        tr = synth.add_noise(synth.track(6), 0.5, 0.6, 0.002, 0.002, -12, seed=3)
        cls.sfx = synth.write_wav(os.path.join(d, "sfx.wav"), synth.add_noise(tr, 2.0, 4.0, 0.5, 0.5, -24, seed=4))

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def items(self, name, items):
        p = os.path.join(self.dir, name)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(items, f)
        return p

    BED = [{"id": "bed1", "kind": "bed", "start": 1.0, "end": 7.0}]

    # ---- pass / fail on measured audio
    def test_bed_with_slow_fades_passes(self):
        code, out = run_gate("--stem", self.good, "--items", self.items("b.json", self.BED))
        self.assertEqual(code, 0, out)
        self.assertIn("RESULT: CODE 0", out)

    def test_bed_with_hard_cuts_is_blocked(self):
        code, out = run_gate("--stem", self.hard, "--items", self.items("b.json", self.BED))
        self.assertEqual(code, 1, out)
        self.assertIn("fade-in heard in", out)
        self.assertIn("fade-out heard in", out)

    def test_sample_rate_is_honoured(self):
        res = os.path.join(self.dir, "r441.json")
        code, out = run_gate("--stem", self.good441, "--items",
                             self.items("b441.json", [{"id": "bed1", "kind": "bed", "start": 4.0, "end": 10.0}]), "--json", res)
        self.assertEqual(code, 0, out)
        with open(res, encoding="utf-8") as f:
            start = json.load(f)["items"][0]["in_window"][0]
        # read as 48 kHz by mistake, the fade would appear around 3.7 s instead of 4.0 s
        self.assertTrue(3.9 <= start <= 4.25, start)

    def test_planned_fade_shorter_than_rule_is_blocked(self):
        code, out = run_gate("--stem", self.good, "--items", self.items("p.json", [dict(self.BED[0], fade_out=0.5)]))
        self.assertEqual(code, 1, out)
        self.assertIn("planned fade-out 0.5 s", out)

    # ---- characters
    def test_long_effect_without_character_is_blocked(self):
        items = [{"id": "tick", "kind": "sfx", "start": 0.5, "end": 0.6, "character": "impact"},
                 {"id": "rumble", "kind": "sfx", "start": 2.0, "end": 4.0}]
        code, out = run_gate("--stem", self.sfx, "--items", self.items("c.json", items))
        self.assertEqual(code, 1, out)
        self.assertIn("without a 'character'", out)

    def test_impact_may_be_sharp_and_continuous_is_measured(self):
        items = [{"id": "tick", "kind": "sfx", "start": 0.5, "end": 0.6, "character": "impact"},
                 {"id": "rumble", "kind": "sfx", "start": 2.0, "end": 4.0, "character": "continuous"}]
        code, out = run_gate("--stem", self.sfx, "--items", self.items("c.json", items))
        self.assertEqual(code, 0, out)

    def test_unknown_character_is_blocked(self):
        items = [{"id": "rumble", "kind": "sfx", "start": 2.0, "end": 4.0, "character": "loud"}]
        code, out = run_gate("--stem", self.sfx, "--items", self.items("c.json", items))
        self.assertEqual(code, 1, out)
        self.assertIn("unknown character", out)

    # ---- what cannot be measured is not OK
    def test_item_outside_the_stem_is_blocked(self):
        items = self.BED + [{"id": "late", "kind": "bed", "start": 20.0, "end": 26.0}]
        code, out = run_gate("--stem", self.good, "--items", self.items("o.json", items))
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL: late: item 20.00-26.00 s is not fully inside the stem", out)

    def test_item_running_past_the_end_of_the_stem_is_blocked(self):
        items = [{"id": "long", "kind": "bed", "start": 1.0, "end": 60.0}]     # the stem is 8 s long
        code, out = run_gate("--stem", self.good, "--items", self.items("o.json", items))
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL: long: ", out)
        self.assertIn("not fully inside the stem", out)

    def test_item_starting_before_the_stem_is_blocked(self):
        items = [{"id": "early", "kind": "bed", "start": -3.0, "end": 7.0}]
        code, out = run_gate("--stem", self.good, "--items", self.items("o.json", items))
        self.assertEqual(code, 1, out)
        self.assertIn("not fully inside the stem", out)

    def test_item_ending_exactly_with_the_stem_passes(self):
        stem = synth.write_wav(os.path.join(self.dir, "to_end.wav"), synth.add_noise(synth.track(8), 0.0, 8.0, 1.5, 1.5, -30))
        items = [{"id": "whole", "kind": "bed", "start": 0.0, "end": 8.0}]
        code, out = run_gate("--stem", stem, "--items", self.items("o.json", items))
        self.assertEqual(code, 0, out)

    def test_fade_in_that_never_reaches_the_level_is_blocked(self):
        # an item a few milliseconds long, right where the sound starts: there is nothing to measure
        items = [{"id": "blip", "kind": "sfx", "start": 0.96, "end": 0.964, "character": "continuous"}]
        code, out = run_gate("--stem", self.hard, "--items", self.items("l.json", items))
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL: blip: level not reached, fade-in cannot be measured", out)

    def test_fade_out_that_never_reaches_the_level_is_blocked(self):
        # the fade-in before this item is fine, so the fade-out is the only problem
        items = [{"id": "blip", "kind": "sfx", "start": 1.42, "end": 1.424, "character": "continuous"}]
        code, out = run_gate("--stem", self.wind, "--items", self.items("l.json", items))
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL: blip: level not reached, fade-out cannot be measured", out)
        self.assertIn("1 failure(s)", out)

    # ---- narration pause rule
    WIND = [{"id": "wind", "kind": "sfx", "start": 1.0, "end": 4.5, "character": "continuous"}]

    def test_short_fade_in_narration_pause_is_blocked(self):
        code, out = run_gate("--stem", self.wind, "--items", self.items("w.json", self.WIND), "--voice", self.voice_stops)
        self.assertEqual(code, 1, out)
        self.assertIn("narration pause", out)

    def test_same_fade_under_narration_passes(self):
        code, out = run_gate("--stem", self.wind, "--items", self.items("w.json", self.WIND), "--voice", self.voice_runs)
        self.assertEqual(code, 0, out)

    def test_without_voice_the_pause_rule_is_reported_as_unchecked(self):
        code, out = run_gate("--stem", self.wind, "--items", self.items("w.json", self.WIND))
        self.assertEqual(code, 0, out)
        self.assertIn("pause rule was not checked", out)

    # ---- exceptions
    def exc(self, **entry):
        return self.items("exc.json", {"exceptions": [dict({"gate": "fade", "item": "bed1", "rule": "*",
                                                              "reason": "test"}, **entry)]})

    def test_exception_with_entry_number_waives(self):
        code, out = run_gate("--stem", self.hard, "--items", self.items("b.json", self.BED),
                             "--exceptions", self.exc(approved_in="ENTRY 1"))
        self.assertEqual(code, 0, out)
        self.assertIn("WAIVED (ENTRY 1)", out)

    def test_exception_without_entry_number_is_ignored(self):
        code, out = run_gate("--stem", self.hard, "--items", self.items("b.json", self.BED), "--exceptions", self.exc())
        self.assertEqual(code, 1, out)
        self.assertIn("IGNORED EXCEPTION", out)

    def test_expired_exception_is_ignored(self):
        code, out = run_gate("--stem", self.hard, "--items", self.items("b.json", self.BED),
                             "--exceptions", self.exc(approved_in="ENTRY 1", expires="2000-01-01"))
        self.assertEqual(code, 1, out)

    # ---- usage errors
    def test_missing_stem_is_usage_error(self):
        code, _ = run_gate("--stem", os.path.join(self.dir, "nope.wav"), "--items", self.items("b.json", self.BED))
        self.assertEqual(code, 2)

    def test_bad_items_are_usage_error(self):
        code, _ = run_gate("--stem", self.good, "--items", self.items("bad.json", [{"id": "x", "kind": "music", "start": 0, "end": 1}]))
        self.assertEqual(code, 2)

    def test_missing_arguments_are_usage_error(self):
        code, _ = run_gate("--stem", self.good)
        self.assertEqual(code, 2)

    # ---- mistakes in the input files
    def test_exception_without_real_entry_reason_or_date_is_ignored(self):
        for bad in ({"approved_in": None}, {"approved_in": False}, {"approved_in": "TODO"}, {"approved_in": "ENTRY 1", "reason": ""},
                    {"approved_in": "ENTRY 1", "expires": "31.12.2020"}, {"approved_in": "ENTRY 1", "expires": "2020-9-1"},
                    {"approved_in": "ENTRY 1", "expires": "31/12/2020"}):
            with self.subTest(bad):
                code, out = run_gate("--stem", self.hard, "--items", self.items("b.json", self.BED), "--exceptions", self.exc(**bad))
                self.assertEqual(code, 1, out)
                self.assertIn("IGNORED EXCEPTION", out)

    def test_same_id_twice_is_usage_error(self):
        code, out = run_gate("--stem", self.hard, "--items", self.items("d.json", self.BED * 2))
        self.assertEqual(code, 2, out)

    def test_narration_file_shorter_than_the_stem_counts_as_a_pause(self):
        short = synth.write_wav(os.path.join(self.dir, "voice_short.wav"), synth.add_tone(synth.track(3), 0.0, 3.0))
        code, out = run_gate("--stem", self.wind, "--items", self.items("w.json", self.WIND), "--voice", short)
        self.assertEqual(code, 1, out)
        self.assertIn("narration pause", out)


if __name__ == "__main__":
    unittest.main()
