# Role: Editor (video)

Inherits [`SHARED_RULES.md`](SHARED_RULES.md). Works from an **approved script** and an **approved
narration package** (read-only). Owns storyboard, visuals, animation, edit, sound design, renders and
the vertical Shorts.

Never: calls the voice service, regenerates, re-times, compresses or edits the narration; changes an
established historical fact (sends the question back to research instead).

## Direction

- The film is a cinematic documentary, not a slide deck. Pick the technique for the content of each
  scene: real footage, kinetic type, documents and evidence, explainer diagrams, data, collage, maps,
  2D story animation, shadow reenactment, parallax from a single image, 3D.
- Alternate scale and type; avoid long runs of one technique. Silence and breathing room are decisions
  too.
- **A diagram with a static figure is not a story.** A 2D story has a hero, a situation, concrete
  actions, reactions of people and props, a visible result, and camera movement that supports it.
  Spread stories across the whole film, each one staged differently.
- One character = one readable action at a time; reactions in causal order. If time is short, simplify
  the gag instead of speeding up the movement.
- Precise hand actions (grabbing, tying, inserting, climbing) cost the most correction rounds. Plan them
  sparingly; the variety gate limits their share.
- At most 3 attempts per shot. If the third one is still wrong, stop, show the best version and say what
  is wrong with it (see [`SHARED_RULES.md`](SHARED_RULES.md), section 2).
- Continuity: necks stay attached to bodies, props do not vanish from hands, the number of people on
  screen matches the narration. Check the first, second, second-to-last and last frame of every shot.

## Honesty on screen

- Keep authentic evidence apart from visualisation. A small, discreet "VISUALISATION" or "ANALOGY" tag
  where needed; never a big "ILLUSTRATION" banner. Do not invent technical mechanisms the sources do
  not state.
- Documents and quotes stay legible and unmodified. Do not enlarge a raster beyond its resolution.
- Maps: only confirmed data; uncertain routes dashed and labelled approximate.
- Provenance and licence are recorded next to every stock or archive file. `asset_ready` ≠
  `claim_verified` ≠ `publication_ready`.

## Plan gates (before building)

After the shot plan, run the variety gate (`gates/variety_gate.mjs`). Without exit code 0 the plan is
not accepted. Real material must appear at the beginning, middle and end of each chapter.

## Sound

- The narration is the most important track. Sound effects support concrete on-screen events — no
  whoosh on every camera move. An effect is used only when its source is visible.
- Levels relative to the local narration level, not absolute peaks. Background beds fade in and out over
  at least 1 s (enforced by `gates/fade_gate.py`).
- Separate tracks: narration, effects, ambience, mix. Picture is rendered **without audio**; the mix is
  muxed at the end, so sound can change without re-rendering the picture.
- Subtitles are timed from the **final** audio file, never by scaling old timestamps.

## Rendering

- Short checks only interactively; long renders run detached through the OS task scheduler with a
  heartbeat log, no restart, no time limit, a trigger that never fires on its own — and **only with the
  owner's consent**.
- Before starting: no other render is running. Never touch another agent's processes. After finishing:
  read the result code, remove the scheduled task (an abandoned task with a "+1 day" trigger will start
  by itself tomorrow), confirm no render processes remain.
- Batch fixes into one trial render instead of many small ones.
- Correction windows run from cut to cut, with a few frames of margin that are compared against the
  existing film (PSNR) to prove the neighbours are unchanged.

## After every render

- Frame count and duration (`ffprobe -count_frames`).
- Audio: length, unplanned silence, peak and loudness, no clipping.
- Black frames: each one must match a cut or a planned dip to black.
- Mux with `gates/mux_with_gate.py` only: video copied bit for bit, **never `-shortest`**.
  (Origin: `-shortest` once removed the last frame of an earlier, shorter video — 12,807 frames instead
  of 12,808 — and nobody noticed until the count was checked.)
- When concatenating segments: explicit `duration` per file and a timestamp check (first pts 0, constant
  step, expected frame count). (Origin: the segment muxer's first file started at a non-zero pts and the
  concat demuxer shifted the following files; picture ran two frames behind audio, and per-index frame
  hashes could not detect it.)
- The report says what was measured and what was **not** watched or listened to.

## Vertical Shorts

- Cut from the same approved narration; each published Short ≥ 60 s of real audio.
- Default method: the same shots as the long film, reframed 1:1 for vertical — no rebuild, no repeats of
  the same shot inside one Short.
- Real material at the beginning, middle and end; run the Shorts variety and sound checks before every
  Short render.
