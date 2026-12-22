"""Synthetic audio for the gate tests: seeded noise and tones with linear fades. No recordings involved."""
import array
import math
import os
import random
import sys
import wave

SR = 48000
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TMP_ROOT = os.path.join(ROOT, ".tmp_tests")   # kept inside the repository folder (ignored by git)


def track(duration, sr=SR):
    return [0.0] * int(round(duration * sr))


def add_noise(tr, start, end, fade_in, fade_out, level_db=-20.0, seed=1, sr=SR):
    """Uniform noise at an RMS of level_db between start and end, with linear amplitude fades inside the window."""
    rng = random.Random(seed)
    amp = 10 ** (level_db / 20) * math.sqrt(3)
    _add(tr, start, end, fade_in, fade_out, sr, lambda i: amp * rng.uniform(-1.0, 1.0))
    return tr


def add_tone(tr, start, end, freq=220.0, level_db=-20.0, fade=0.02, sr=SR):
    amp = 10 ** (level_db / 20) * math.sqrt(2)
    _add(tr, start, end, fade, fade, sr, lambda i: amp * math.sin(2 * math.pi * freq * i / sr))
    return tr


def _add(tr, start, end, fade_in, fade_out, sr, gen):
    a, b = int(round(start * sr)), int(round(end * sr))
    fi, fo = max(1, int(round(fade_in * sr))), max(1, int(round(fade_out * sr)))
    for i in range(a, min(b, len(tr))):
        g = min(1.0, (i - a) / fi, (b - i) / fo)
        tr[i] += g * gen(i - a)


def write_wav(path, samples, sr=SR):
    a = array.array("h", (max(-32767, min(32767, int(v * 32767))) for v in samples))
    if sys.byteorder == "big":
        a.byteswap()
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(a.tobytes())
    return path
