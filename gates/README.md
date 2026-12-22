# Gates

A gate is a small script that answers one question. It returns a code, and the render only goes ahead if
that code is 0.

| Code | Meaning |
|---|---|
| `0` | passed |
| `1` | blocked, with a list of every problem |
| `2` | bad input, for example wrong arguments or a missing file |

All three gates here started with a mistake that really happened, usually more than once. Each section
below says which one.

| Gate | Runs on | Blocks | Requires |
|---|---|---|---|
| [`variety_gate.mjs`](variety_gate.mjs) | a chapter's shot plan (JSON) | monotonous plans before anything is built | Node.js |
| [`fade_gate.py`](fade_gate.py) | an audio stem + its item list | hard-cut background beds and continuous effects | Python (stdlib) |
| [`mux_with_gate.py`](mux_with_gate.py) | silent picture master + final mix | muxing while a checked stem fails; lost frames; changed picture | Python, FFmpeg |

Shared: [`exceptions.example.json`](exceptions.example.json). It's the only way to override a gate.

---

## variety_gate.mjs: plan variety

**The mistake.** Chapters kept turning into long runs of one technique. When we checked one of them, about
60 % of it was flat 2D with people who barely moved. Real archive material disappeared for minutes. Several
shots in a row needed precise hand actions, like grabbing, tying or climbing, and nothing else in the film
took so many rounds of fixes. The supervisor wrote the same notes chapter after chapter. So the notes became a
script, and it runs before a plan is accepted.

**Rules.** R0 schema · R0t no gaps or overlaps above 0.05 s and no id used twice · R1 real material share ≥ 5 % · R2 real material in each third (info) · R3 no
stretch without real material longer than 180 s · R4 at least 3 kinds, none above 90 % · R5 same
technique twice in a row (warning) · R6 every real shot has a file or a sourced candidate · R7 at least 3
graphic techniques · R8 hand-work shots ≤ 20 % of the time and never two in a row. Thresholds live in
[`variety.config.json`](variety.config.json); rules can be made informational per channel with
`info_only`. If your shots overlap on purpose, for example for transitions, raise `timeline_tolerance_s` there.

R6 only checks that the field is filled in, not that the file exists or that the licence is right.

```sh
node gates/variety_gate.mjs plan.json [--config variety.config.json] [--exceptions exceptions.json] [--json result.json]
```

Sample output (synthetic plan):

```
VARIETY GATE: plan_fail.json | 4 shots, 300.0 s
  OK     R0 schema: every shot has id, start, end, kind, technique, hands
  OK     R0t timeline: no gaps, overlaps or repeated ids
  FAIL   R1 real material share: 3.3% of time (10.0 s, 1 shot); minimum 5.0%
  INFO   R2 real material by third: start 10.0 s, middle 0.0 s, end 0.0 s
  FAIL   R3 longest run without real material: 290.0 s (10.0-300.0 s); maximum 180 s
  OK     R4a kinds: 3: ANIM 93%, PHOTO 3%, MAP 3%; minimum 3
  FAIL   R4b dominant kind: ANIM 93.3%; maximum 90.0%
  WARN   R5 same technique twice in a row: A2-A3 story_2d
  FAIL   R6 real shots have a file or candidate: missing: A1
  FAIL   R7 graphic techniques: 2: ANIM (A2, A3); MAP (A4); minimum 3
  FAIL   R8a hands share: 93.3% (280.0 s: A2, A3); maximum 20.0%
  FAIL   R8b hands in two consecutive shots: A2-A3
RESULT: CODE 1, plan blocked (7 failures), notes: 2
```

## fade_gate.py: fades of beds and continuous effects

**The mistake.** The fades were typed into the sound plans by hand, and nobody measured them. The sea, the
wind and the crowd kept starting and stopping in 0.1–0.4 s. When I finally listened through one chapter, all
eleven of its sound sections had at least one hard cut.

There was a second mistake, in an earlier short video. A 44.1 kHz narration was read as 48 kHz, and the voice
came out about 9 % too fast and too high. So the gate reads each WAV **at its own sample rate**.

**Rules.** Beds fade over ≥ 1.0 s (shorter beds ≥ 25 % of their length, min 0.6 s). Effects carry a
`character`: `continuous` ≥ 0.3 s in/out, `crowd` ≥ 0.3 s in and ≥ 1.0 s out, `impact` and `action`
may be sharp; an effect longer than 1.5 s without a character fails. A fade that falls in a narration
pause needs 1.0 s. An item that can't be measured, because it isn't fully inside the recording or never
reaches its level, fails. The audio is measured, not the plan: RMS envelope (100 ms window), a transition is the
time between L−30 dB and L−2 dB, and must be ≥ 0.6 × the rule.

```sh
python gates/fade_gate.py --stem bed.wav --items bed_items.json [--voice narration.wav] [--exceptions exceptions.json] [--json result.json]
```

When two sounds overlap on one stem, the gate can't measure them and only warns. Use `--strict-overlap` to
block that too, or put them on separate stems.

What it can still miss: a sound that starts suddenly a few dB below its full level and gets louder later, a gap
in the middle, and an effect with the wrong character. It only checks the sounds on
the list. If you forget to list one, it won't notice. For impact and action sounds it only checks that they fit
inside the recording. That's why I still listen to everything.

## mux_with_gate.py: the only way to join picture and sound

**The mistake.** We joined the picture and sound of an earlier, shorter video with `ffmpeg -shortest`, and the
last frame disappeared. There were 12,807 frames instead of 12,808. Nobody noticed until we counted them.
Sound mixes also got into the final file before anyone had measured them.

**What it does.** Runs `fade_gate.py` on every `--check STEM ITEMS` pair and refuses on any failure;
never overwrites; works under a temporary name until everything is checked; copies the video stream unchanged; never uses `-shortest`; then proves the result:
audio length within one frame of the video, frame count equal to the master, video packets
MD5-identical to the master. A result that fails is renamed `*.REJECTED.mp4`. The SHA-256 of a good
result is appended to `SHA256.txt`.

The fade checks run on the stems you name, not on the mix itself. If you fix a stem, export the mix again,
because the script can't tell that it's old. The default is 30 fps. For any other frame rate add `--fps`. Use
`.mp4` or `.mov`, not `.mkv`.

**Found while building this skeleton.** One FFmpeg build's AAC encoder spun forever on mono at 192 kb/s
(mono at 96 kb/s and stereo at 192 kb/s finished in under a second). The mux now runs FFmpeg with
`-nostdin`, no inherited stdin, and a time limit derived from the picture's length; a timeout is a
failure (code 1), never a silent hang in the middle of a render chain.

```sh
python gates/mux_with_gate.py picture.mp4 mix.wav out/film_v1.mp4 --check bed.wav bed_items.json --check sfx.wav sfx_items.json
```

## Exceptions

Sometimes the rule is wrong for one moment, for example a hard stop on the word "silence" or a chapter with
no surviving photographs. The exceptions file records that decision instead of weakening the gate:

```json
{ "gate": "fade", "rule": "fade_out", "item": "bed_harbour",
  "reason": "Intentional hard stop on the word 'silence'", "approved_in": "ENTRY 3" }
```

- `approved_in` is the supervisor/owner entry number that approved it. **Without a number or
  a `reason` the entry is ignored** and printed as `IGNORED EXCEPTION`.
- `expires` (optional, `YYYY-MM-DD`) makes an exception temporary. With a date in any other format
  the entry is ignored.
- `measured` (optional) records the value that was measured when the exception was accepted, so a later
  reader can see what was waived. The gates here do not read it.
- A waived failure is still printed (`WAIVED (ENTRY 3)`), so the exception stays visible in every report.
- Variety exceptions name the `plan` file (or `*`) and a rule id; fade exceptions name the `item` and a
  rule (`fade_in`, `fade_out`, `character`, `overlap`, `outside`, or `*`).
- Keep a separate exceptions file for each chapter, because an exception goes by name only.

## Tests

All tests use synthetic data generated at run time (seeded noise and tones, a test pattern video). No
recordings, no network.

```sh
python run_tests.py                                              # everything, from the repository root
python -I -m unittest discover -s gates/tests -v                 # Python gates only
node gates/tests/test_variety_gate.mjs                           # variety gate only
```

The mux tests that need FFmpeg are skipped (not failed) when it is not installed.
