"""Tests for mux_with_gate.py on a synthetic 2-second test pattern and synthetic audio.

The refusal tests need no FFmpeg (the gate refuses before FFmpeg is called). The mux tests are skipped
when ffmpeg/ffprobe are not available (FFMPEG / FFPROBE environment variables or PATH).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import synth

GATE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mux_with_gate.py")
FFMPEG = os.environ.get("FFMPEG") or shutil.which("ffmpeg")
FFPROBE = os.environ.get("FFPROBE") or shutil.which("ffprobe")


def run_mux(*args):
    r = subprocess.run([sys.executable, "-I", GATE, *args], capture_output=True, text=True, encoding="utf-8",
                       stdin=subprocess.DEVNULL, timeout=120)
    return r.returncode, r.stdout + r.stderr


class MuxWithGateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.makedirs(synth.TMP_ROOT, exist_ok=True)
        cls._tmp = tempfile.TemporaryDirectory(dir=synth.TMP_ROOT)
        d = cls.dir = cls._tmp.name
        # 2.0 s of audio: a 1.6 s bed with 0.7 s fades (rule for a bed under 4 s: at least 0.6 s)
        cls.good_stem = synth.write_wav(os.path.join(d, "good.wav"), synth.add_noise(synth.track(2.0), 0.2, 1.8, 0.7, 0.7, -30))
        cls.bad_stem = synth.write_wav(os.path.join(d, "bad.wav"), synth.add_noise(synth.track(2.0), 0.3, 1.7, 0.03, 0.03, -30))
        cls.long_mix = synth.write_wav(os.path.join(d, "long_mix.wav"), synth.add_noise(synth.track(3.0), 0.0, 3.0, 0.9, 0.9, -30))
        cls.items_good = cls.write(d, "good.json", [{"id": "bed1", "kind": "bed", "start": 0.2, "end": 1.8}])
        cls.items_bad = cls.write(d, "bad.json", [{"id": "bed1", "kind": "bed", "start": 0.3, "end": 1.7}])
        cls.picture = os.path.join(d, "picture.mp4")
        if FFMPEG:
            subprocess.run([FFMPEG, "-nostdin", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=160x90:rate=30:duration=2",
                            "-c:v", "libx264", "-pix_fmt", "yuv420p", cls.picture], check=True, stdin=subprocess.DEVNULL)
        else:
            with open(cls.picture, "wb") as f:   # placeholder: only the refusal tests run without FFmpeg
                f.write(b"not a video")

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    @staticmethod
    def write(d, name, data):
        p = os.path.join(d, name)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(data, f)
        return p

    def out(self, name):
        return os.path.join(self.dir, "out", name)

    def test_gate_failure_refuses_mux(self):
        out = self.out("refused.mp4")
        code, text = run_mux(self.picture, self.bad_stem, out, "--check", self.bad_stem, self.items_bad)
        self.assertEqual(code, 1, text)
        self.assertIn("REFUSED", text)
        self.assertFalse(os.path.exists(out))

    def test_existing_output_is_never_overwritten(self):
        out = self.out("exists.mp4")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "wb") as f:
            f.write(b"keep me")
        code, text = run_mux(self.picture, self.good_stem, out, "--check", self.good_stem, self.items_good)
        self.assertEqual(code, 2, text)
        with open(out, "rb") as f:
            self.assertEqual(f.read(), b"keep me")

    def test_missing_input_is_usage_error(self):
        code, _ = run_mux(os.path.join(self.dir, "none.mp4"), self.good_stem, self.out("x.mp4"),
                          "--check", self.good_stem, self.items_good)
        self.assertEqual(code, 2)

    @unittest.skipUnless(FFMPEG and FFPROBE, "ffmpeg/ffprobe not available")
    def test_good_mux_keeps_every_frame(self):
        out = self.out("good.mp4")
        code, text = run_mux(self.picture, self.good_stem, out, "--check", self.good_stem, self.items_good)
        self.assertEqual(code, 0, text)
        self.assertIn('"frames": 60', text)
        self.assertIn('"video_packets_identical": true', text)
        with open(os.path.join(os.path.dirname(out), "SHA256.txt"), encoding="utf-8") as f:
            self.assertIn("good.mp4", f.read())

    @unittest.skipUnless(FFMPEG and FFPROBE, "ffmpeg/ffprobe not available")
    def test_mix_longer_than_picture_is_rejected(self):
        out = self.out("long.mp4")
        code, text = run_mux(self.picture, self.long_mix, out, "--check", self.good_stem, self.items_good)
        self.assertEqual(code, 1, text)
        self.assertIn("durations differ", text)
        self.assertFalse(os.path.exists(out))
        self.assertTrue(os.path.exists(self.out("long.REJECTED.mp4")))

    @unittest.skipUnless(FFMPEG and FFPROBE, "ffmpeg/ffprobe not available")
    def test_unverified_result_never_gets_the_final_name(self):
        out = self.out("film.mkv")     # ffprobe reports no stream duration for .mkv
        code, text = run_mux(self.picture, self.good_stem, out, "--check", self.good_stem, self.items_good)
        self.assertEqual(code, 1, text)
        self.assertFalse(os.path.exists(out), text)

    @unittest.skipUnless(FFMPEG and FFPROBE, "ffmpeg/ffprobe not available")
    def test_second_run_does_not_delete_the_first_result(self):
        out, check = self.out("shared.mp4"), ["--check", self.good_stem, self.items_good]
        slow = subprocess.Popen([sys.executable, "-I", GATE, self.picture, self.good_stem, out, *(check * 6)],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        code, text = run_mux(self.picture, self.good_stem, out, *check)
        self.assertEqual(code, 0, text)
        self.assertEqual(slow.wait(timeout=120), 1)
        self.assertTrue(os.path.exists(out))


if __name__ == "__main__":
    unittest.main()
