#!/usr/bin/env python3
"""mux_with_gate.py - joins a silent picture master with the final mix, but only after the sound gates pass on its stems.

Why it exists:
  1. An earlier, shorter video was muxed with `-shortest`; the last frame disappeared (12,807 frames
     instead of 12,808) and nobody noticed until the frame count was checked.
  2. Mixes were muxed before anyone measured them; hard-cut background beds reached the final file.
  So the mux itself refuses to run unless every fade-gate check returns 0, never uses -shortest, and
  proves afterwards that the picture is bit-identical and as long as the sound.

What it does
  - runs fade_gate.py for each --check STEM ITEMS pair; any code 1 -> no mux (exit 1). It checks the stems
    you name, not the mix itself: after fixing a stem, export the mix again
  - refuses to overwrite an existing output (exit 2)
  - works on *.UNCHECKED-<number>.<ext>; the film gets its real name only after every check has passed
  - ffmpeg: video stream copied unchanged (-c:v copy), audio AAC 48 kHz, NO -shortest
  - afterwards: audio duration within one frame of the video duration, frame count = input frame count,
    MD5 of the video packets = input; appends the SHA-256 of the result to SHA256.txt next to it
  - if a post-mux check fails, the output is renamed *.REJECTED.<ext> and the exit code is 1

Usage
  python mux_with_gate.py PICTURE.mp4 MIX.wav NEW_OUTPUT.mp4 --check STEM.wav ITEMS.json
                          [--check ...] [--voice NARRATION.wav] [--exceptions EXCEPTIONS.json]
                          [--fps 30] [--ab 192k] [--ac 2]
  FFmpeg/ffprobe are taken from the FFMPEG / FFPROBE environment variables or from PATH.

Exit codes: 0 muxed and verified, 1 blocked (gate or verification failed), 2 usage error.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FADE_GATE = os.path.join(HERE, "fade_gate.py")


def tool(name):
    return os.environ.get(name.upper()) or shutil.which(name)


def probe_duration(ffprobe, path, stream):
    r = subprocess.run([ffprobe, "-v", "error", "-select_streams", stream, "-show_entries", "stream=duration",
                        "-of", "csv=p=0", path], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return float(r.stdout.strip().split(",")[0])


def count_frames(ffprobe, path):
    r = subprocess.run([ffprobe, "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                        "stream=nb_read_frames", "-of", "csv=p=0", path], capture_output=True, text=True,
                       stdin=subprocess.DEVNULL)
    return int(r.stdout.strip().split(",")[0])


def video_packets_md5(ffmpeg, path):
    r = subprocess.run([ffmpeg, "-nostdin", "-v", "error", "-i", path, "-map", "0:v", "-c", "copy", "-f", "md5", "-"],
                       capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return r.stdout.strip()


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 22), b""):
            h.update(block)
    return h.hexdigest()


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Mux picture + mix only after the sound gates pass.")
    p.add_argument("picture")
    p.add_argument("mix")
    p.add_argument("output")
    p.add_argument("--check", nargs=2, action="append", metavar=("STEM", "ITEMS"), required=True,
                   help="stem and its items list for fade_gate.py (repeatable)")
    p.add_argument("--voice")
    p.add_argument("--exceptions")
    p.add_argument("--fps", type=float, default=30.0)
    p.add_argument("--ab", default="192k")
    p.add_argument("--ac", default="2")
    a = p.parse_args(argv)

    if not a.fps > 0:
        print("USAGE ERROR: --fps must be above 0")
        return 2
    for f in (a.picture, a.mix):
        if not os.path.isfile(f):
            print("USAGE ERROR: missing", f)
            return 2
    if os.path.exists(a.output):
        print("USAGE ERROR: output already exists, not overwriting:", a.output)
        return 2

    codes = []
    for stem, items in a.check:
        cmd = [sys.executable, "-I", FADE_GATE, "--stem", stem, "--items", items]
        if a.voice:
            cmd += ["--voice", a.voice]
        if a.exceptions:
            cmd += ["--exceptions", a.exceptions]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
        print(r.stdout.rstrip())
        if r.stderr.strip():
            print(r.stderr.rstrip())
        codes.append(r.returncode)
    if any(c == 2 for c in codes):
        print("USAGE ERROR: a sound gate could not run; no mux")
        return 2
    if any(codes):
        print(f"REFUSED: sound gate codes {codes}; no mux")
        return 1

    ffmpeg, ffprobe = tool("ffmpeg"), tool("ffprobe")
    if not ffmpeg or not ffprobe:
        print("USAGE ERROR: ffmpeg/ffprobe not found (set FFMPEG and FFPROBE or add them to PATH)")
        return 2
    os.makedirs(os.path.dirname(os.path.abspath(a.output)), exist_ok=True)
    # The film gets its real name only after every check has passed. Until then it is our own work file.
    root, ext = os.path.splitext(a.output)
    work = f"{root}.UNCHECKED-{os.getpid()}{ext}"
    # A hung encoder must never block a render chain forever: while testing this script, one FFmpeg build's
    # AAC encoder spun indefinitely on mono at 192 kb/s (mono 96 kb/s and stereo 192 kb/s were fine).
    # So the mux has a time limit derived from the picture's length, and a timeout is a failure (code 1).
    try:
        limit = 120 + 4 * probe_duration(ffprobe, a.picture, "v:0")
    except ValueError:
        print("USAGE ERROR: ffprobe cannot read the picture's video stream:", a.picture)
        return 2
    try:
        r = subprocess.run([ffmpeg, "-nostdin", "-v", "error", "-i", a.picture, "-i", a.mix, "-map", "0:v:0", "-map", "1:a:0",
                            "-c:v", "copy", "-c:a", "aac", "-b:a", a.ab, "-ar", "48000", "-ac", a.ac,
                            "-movflags", "+faststart", work], capture_output=True, text=True,
                           stdin=subprocess.DEVNULL, timeout=limit)
    except subprocess.TimeoutExpired:
        if os.path.exists(work):
            os.remove(work)   # our own partial output
        print(f"FAILED: ffmpeg did not finish within {limit:.0f} s (hung encoder?); try another --ab/--ac; no retry")
        return 1
    if r.returncode:
        print("FAILED: ffmpeg:", r.stderr[-800:])
        if os.path.exists(work):
            os.remove(work)   # our own partial output
        return 1

    try:
        m = {"video_s": probe_duration(ffprobe, work, "v:0"), "audio_s": probe_duration(ffprobe, work, "a:0"),
             "frames": count_frames(ffprobe, work), "frames_in": count_frames(ffprobe, a.picture),
             "video_packets_identical": video_packets_md5(ffmpeg, work) == video_packets_md5(ffmpeg, a.picture)}
    except ValueError:
        print("FAILED: ffprobe cannot read the length or frame count of the result (use .mp4 or .mov); left as", work)
        return 1
    print(json.dumps(m))
    bad = [msg for msg, ok in (
        ("audio and video durations differ by more than one frame", abs(m["video_s"] - m["audio_s"]) <= 1 / a.fps + 1e-3),
        ("frame count differs from the picture master", m["frames"] == m["frames_in"]),
        ("video packets differ from the picture master", m["video_packets_identical"])) if not ok]
    if bad:
        rejected = root + ".REJECTED" + ext
        os.replace(work, rejected)
        print("FAILED:", "; ".join(bad))
        print("output renamed to", rejected)
        return 1
    try:
        if os.path.exists(a.output):
            raise FileExistsError
        os.rename(work, a.output)
    except FileExistsError:
        print("FAILED: another run created the output in the meantime, not overwriting; this result is", work)
        return 1
    digest = sha256(a.output)
    with open(os.path.join(os.path.dirname(os.path.abspath(a.output)), "SHA256.txt"), "a", encoding="utf-8") as f:
        f.write(f"{digest}  {os.path.basename(a.output)}\n")
    print("MUX OK:", a.output, "sha256", digest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
