# Demo: from a plan to a finished clip

This is a small 8-second scene that goes through the same steps as a real chapter. A lighthouse lamp turns
on, a boat's route appears on a map, a logbook page lands on a desk and a shadow walks to an open door.

Everything you see and hear is made by code. I can't put stock footage or archive photos here, because
their licences usually don't let you share the files themselves.

![The demo scene: a lighthouse lamp, a route on a map, a logbook page, a figure walking to a door](preview.gif)

*The scene is this simple on purpose. It shows how the work goes, not what the real films look like.*

## Run it

```sh
python demo/run_demo.py                               # 1-4: plan and gates, then STOP: waiting for render consent (exit 3)
python demo/run_demo.py --approve-render <render_id>  # the owner's yes for this exact plan: 5-6 render + mux (exit 0)
python demo/run_demo.py --plan demo/plan_bad.json     # monotonous plan: variety gate blocks it (exit 1)
python demo/run_demo.py --bad-fades                   # hard-cut background bed: fade gate blocks it (exit 1)
```

| Step | What happens | Stops when |
|---|---|---|
| 1 plan | reads [`plan.json`](plan.json), checks the shots tile the timeline, derives a `render_id` from the plan | gaps/overlaps |
| 2 variety gate | [`../gates/variety_gate.mjs`](../gates/variety_gate.mjs) with [`variety.demo.json`](variety.demo.json) | code 1 |
| 3 sound | builds bed and effect stems from seeded noise; each effect names its source on screen | — |
| 4 fade gate | [`../gates/fade_gate.py`](../gates/fade_gate.py) on each stem | code 1 |
| 5 consent + render | without `--approve-render <render_id>` it stops (exit 3); with it, draws 240 frames and encodes a silent picture master; counts frames | wrong id, frame count |
| 6 mux with gate | [`../gates/mux_with_gate.py`](../gates/mux_with_gate.py): re-runs the sound gates, copies the video, checks length, frames and packet hashes | any check |

The `render_id` is a hash of the plan: change one shot and the old approval stops working. Paid voice plans
follow the same rule. The script doesn't know who typed the approval, so what stops an agent from approving its
own render are its rules and the permission prompts in Claude Code. One yes covers the plan, not one run, so the
same command will render it again.

The demo's variety config makes R1 (real material share) informational, because a synthetic demo has no
real archive material; everything else is the same as in
[`gates/variety.config.json`](../gates/variety.config.json).

Output goes to `demo/out/<render_id>/run_NNN/` (ignored by git), never overwriting an earlier run.

The picture at the top, [`preview.gif`](preview.gif), was converted from the demo once:

```sh
ffmpeg -i picture_master.mp4 -vf "fps=15,split[a][b];[a]palettegen[p];[b][p]paletteuse=dither=none" -loop 0 preview.gif
```

## How it's drawn

[`synthetic.py`](synthetic.py) draws the frames with plain Python, so the demo runs anywhere. The scenes in
the real films are made with HyperFrames and Three.js, which you don't need here.
