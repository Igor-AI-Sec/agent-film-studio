# Agent Film Studio

I made a 25-minute documentary with a team of Claude agents. This is how the team works.

![Six short scenes: a shadow figure jumping onto an ice floe, a sinking ship losing a funnel, a balloon over the ice, a man in a red darkroom, three men leaving footprints in the snow, a tilting lifeboat](docs/films.gif)

*Scenes from this film and the next one. All of this is drawn by code.*

| The film | |
|---|---|
| Length | 25 minutes |
| Time to make | 29 days of work |
| Cost | about 145 USD a month for the Claude plans and ElevenLabs (Claude prices before tax, electricity not included) |
| Check scripts | more than 30 |

## How it works

One agent does the research, writes the script and prepares the AI voice. The editor builds the scenes, and
a supervisor checks them and sends the bad ones back.

```mermaid
flowchart LR
    A[Script and voice] --> B[Editor builds]
    B --> C{Checks}
    C -- problem --> B
    C -- ok --> D{My yes}
    D --> E[Render]
    E --> F([I watch it])
    F -- notes --> B
```

Agents forget. After a while they started repeating old mistakes, even though they had notes on what to
watch for. So the common ones became gates: scripts that check an agent's work and stop it if something is
wrong. If a gate finds a problem, nothing gets rendered.

Only I can approve a render, a download or a paid voice generation. I also watch everything myself,
because the agents still can't tell when something is boring.

I designed the process and the rules, and I decided what stayed in. Claude wrote the code and built the
scenes, and I helped write the check scripts.

## How a mistake becomes a check

![Two frames of the same 3D scene, a balloon in a wooden shed. Before: the ropes go through the middle sail and disappear behind it. After: the sails hang clear of the ropes, which run down to the ring above the basket.](docs/before_after.png)

This is from the next film. On the left, the ropes go straight through the balloon's sail. No script caught
it and neither did the supervisor. I saw it when I was watching. On the right it's fixed, and now there's a
script that checks for it.

That script only works with my 3D scenes, but the ones in this repository stop an agent in the same way.
Here one gets a plan with only one kind of shot (I cut the output to the important lines):

```
VARIETY GATE: plan_bad.json | 2 shots, 8.0 s
  FAIL   R4a kinds: 1: ANIM 100%; minimum 3
  FAIL   R4b dominant kind: ANIM 100.0%; maximum 90.0%
  FAIL   R7 graphic techniques: 1: ANIM (D1, D2); minimum 3
RESULT: CODE 1, plan blocked (3 failures), notes: 3
STOP: variety gate code 1; nothing is rendered
```

A script returns `0` when everything is fine, `1` when it blocks and `2` when it got bad input. Only `0` lets
the work go on.

## Try it

You need Python 3.10+, Node.js 20+ and FFmpeg. There's nothing else to install, and it doesn't need any keys.

```sh
python demo/run_demo.py                               # checks the plan and sound, then waits for your yes
python demo/run_demo.py --approve-render <render_id>  # your yes: renders the 8-second clip
python demo/run_demo.py --plan demo/plan_bad.json     # a boring plan gets blocked
python demo/run_demo.py --bad-fades                   # sound that cuts off gets blocked
python run_tests.py                                   # all the tests
```

The first command prints the `render_id` you need for the second one.

To try it with Claude Code, start `claude` in this folder and say:

> You are the editor. Read `agents/SHARED_RULES.md` and `agents/editor.md` and follow them.
> Run `python demo/run_demo.py` and tell me what the gates said.

Setting up the whole team is described in [`agents/README.md`](agents/README.md).

## What's inside

| | |
|---|---|
| [`LESSONS.md`](LESSONS.md) | the mistakes that cost the most time. **Start here** |
| [`agents/`](agents/) | instructions for each agent and the rules they share |
| [`handoff/`](handoff/) | how the agents write to each other |
| [`gates/`](gates/) | three of these check scripts, with tests |
| [`voice_gate/`](voice_gate/) | stops anything paid until I say yes (switched off here) |
| [`demo/`](demo/) | a small 8-second scene, so you can try the whole thing |

It's not a ready-made film factory. Apart from the GIF at the top and the before-and-after picture, it
contains no material from the films, and there are no keys or personal data. The code is simpler than what I
use every day. The scripts that check hands and movement are only described in the lessons, because they only
work with my 3D scenes.

## Licence

MIT, see [`LICENSE`](LICENSE). The tools have their own licences: [`DEPENDENCIES.md`](DEPENDENCIES.md).
