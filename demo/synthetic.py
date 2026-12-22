"""Synthetic picture and sound for the demo scene. Standard library only.

Pictures are drawn with flat rectangles into raw RGB frames (a stand-in for the production engines,
which are HTML + GSAP in HyperFrames and Three.js). Sounds are seeded noise with linear fades.
Nothing here is a photograph, a recording or a real document.
"""
import array
import math
import random
import sys
import wave

SR = 48000
NIGHT, PAPER, INK, GOLD, RED, DESK, CARD, DUSK = (
    (12, 16, 32), (217, 207, 186), (26, 23, 19), (214, 179, 106), (200, 50, 31), (40, 30, 22), (241, 236, 223), (230, 196, 150))


# ------------------------------------------------------------------ picture
def ease_out(u):
    u = min(1.0, max(0.0, u))
    return 1 - (1 - u) ** 3


def mix(c1, c2, u):
    u = min(1.0, max(0.0, u))
    return tuple(int(a + (b - a) * u) for a, b in zip(c1, c2))


class Frame:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.buf = bytearray(bytes(bg) * (w * h))

    def rect(self, x0, y0, x1, y1, color):
        x0, x1 = max(0, int(x0)), min(self.w, int(x1))
        y0, y1 = max(0, int(y0)), min(self.h, int(y1))
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(color) * (x1 - x0)
        for y in range(y0, y1):
            i = (y * self.w + x0) * 3
            self.buf[i:i + len(row)] = row


def draw(shot, t, w, h, total):
    """Draw one frame of `shot` at film time t (seconds)."""
    u = (t - shot["start"]) / (shot["end"] - shot["start"])
    s = w / 480.0                                   # layout is designed at 480 x 270
    look = shot["look"]
    if look == "lamp":
        f = Frame(w, h, NIGHT)
        f.rect(220 * s, 110 * s, 260 * s, h, (70, 72, 80))                       # tower
        lit = t >= 1.0                                                          # the click at 1.0 s
        f.rect(222 * s, 84 * s, 258 * s, 110 * s, GOLD if lit else (45, 45, 50))  # lamp
        if lit:
            f.rect(258 * s, 92 * s, (258 + 200 * ease_out((t - 1.0) / 0.8)) * s, 102 * s, mix(NIGHT, GOLD, 0.55))  # beam
    elif look == "map":
        f = Frame(w, h, PAPER)
        f.rect(0, 0, 70 * s, h, (160, 150, 128))                                 # coast
        f.rect(400 * s, 120 * s, 430 * s, 150 * s, (160, 150, 128))             # the rock
        f.rect(70 * s, 133 * s, (70 + 330 * ease_out(u * 1.2)) * s, 137 * s, RED)  # route
        f.rect(410 * s, 128 * s, 420 * s, 142 * s, INK)                          # lighthouse dot
    elif look == "document":
        f = Frame(w, h, DESK)
        y = -150 + 215 * ease_out(u / 0.267)                                     # lands at 3.9 s
        f.rect(140 * s, y * s, 340 * s, (y + 140) * s, CARD)
        for k in range(6):
            f.rect(158 * s, (y + 20 + 18 * k) * s, (300 - 25 * (k % 3)) * s, (y + 24 + 18 * k) * s, INK)
        f.rect(300 * s, (y + 110) * s, 330 * s, (y + 134) * s, RED)              # stamp
    elif look == "shadow":
        f = Frame(w, h, DUSK)
        f.rect(0, 200 * s, w, h, (150, 120, 90))                                 # floor
        f.rect(400 * s, 80 * s, 440 * s, 200 * s, mix((90, 70, 50), NIGHT, u))   # door opening onto the night
        x = 40 + 320 * u
        bob = 3 * abs(math.sin(u * math.pi * 6))
        f.rect(x * s, (118 - bob) * s, (x + 26) * s, (198 - bob) * s, INK)        # body
        f.rect((x + 4) * s, (96 - bob) * s, (x + 22) * s, (114 - bob) * s, INK)   # head
    else:  # closing
        f = Frame(w, h, (11, 10, 9))
        half = 200 * ease_out(u * 1.5)
        f.rect((240 - half) * s, 132 * s, (240 + half) * s, 138 * s, GOLD)
    fade = min(1.0, (total - t) / 0.5)                                           # dip to black at the very end
    if fade < 1.0:
        f.buf = bytearray(int(b * max(0.0, fade)) for b in f.buf)
    f.rect(0, h - 3 * s, w * t / total, h, GOLD)                                  # progress bar
    return bytes(f.buf)


# ------------------------------------------------------------------ sound
def silence(duration):
    return [0.0] * int(round(duration * SR))


def add_noise(track, start, end, fade_in, fade_out, level_db, seed):
    rng = random.Random(seed)
    amp = 10 ** (level_db / 20) * math.sqrt(3)
    a, b = int(round(start * SR)), int(round(end * SR))
    fi, fo = max(1, int(round(fade_in * SR))), max(1, int(round(fade_out * SR)))
    for i in range(a, min(b, len(track))):
        track[i] += min(1.0, (i - a) / fi, (b - i) / fo) * amp * rng.uniform(-1.0, 1.0)
    return track


def write_wav(path, samples):
    a = array.array("h", (max(-32767, min(32767, int(v * 32767))) for v in samples))
    if sys.byteorder == "big":
        a.byteswap()
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(a.tobytes())
