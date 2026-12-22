# Agents

Each agent is a separate Claude Code session with its own folder. When it starts, it reads a short
`CLAUDE.md` that points to the shared rules and to the instructions for its role. There's a template in
[`CLAUDE.template.md`](CLAUDE.template.md).

The files below sound dry on purpose. The model reads them, so they have to be clear.

| File | Role |
|---|---|
| [`SHARED_RULES.md`](SHARED_RULES.md) | consent, fail-closed, one heavy process, never overwrite, honest reporting |
| [`research_and_script.md`](research_and_script.md) | sources, confidence labels, script, Shorts map, platform audit |
| [`voice.md`](voice.md) | the AI voice-over, behind the approval gate |
| [`editor.md`](editor.md) | storyboard, animation, edit, sound, renders, Shorts |
| [`supervisor.md`](supervisor.md) | audits, numbered orders, gates |

Research and script are one role here, but you can split them between two agents.

At first the supervisor ran on a stronger model and the editor on a faster one. The weaker model made too
many mistakes in the 3D scenes, so now both use the stronger one.

## Set up the whole team

[Claude Code](https://code.claude.com/docs/en/overview) reads a file called `CLAUDE.md` from the
folder you start it in. That's how a session gets its role.

1. Next to `agents/`, make a folder for each role, for example `editor/` and `supervisor/`.
2. Copy [`CLAUDE.template.md`](CLAUDE.template.md) into each one as `CLAUDE.md` and fill in the blanks.
3. Keep the order and report files in one shared [`handoff/`](../handoff/) folder. Copy the two templates there
   as `SUPERVISOR_ORDERS.md` and `EDITOR_REPORT.md`.
4. Start `claude` in each folder, each in its own terminal. The first time, it asks if it may load the rules
   from outside that folder. Say yes, or the agent starts without them. Let only one agent build or render at a
   time.
5. For real films, install the rendering tools from [`DEPENDENCIES.md`](../DEPENDENCIES.md). For a paid
   voice, write your own connection for [`voice_gate/`](../voice_gate/). The one here is switched off and has
   no key.

Claude Code doesn't run the gates on its own. The agents are told to run them. If you want them enforced,
connect them to [hooks](https://code.claude.com/docs/en/hooks), for example a `PreToolUse` hook that blocks a
render until every gate returns `0`. A hook blocks with exit code 2, so wrap the gate: turn its 1 into a 2.
That part isn't included.

## Communication

```mermaid
sequenceDiagram
    participant O as Owner
    participant S as Supervisor
    participant E as Editor
    participant V as Voice
    O->>S: brief + priorities
    S->>E: ENTRY 12 (P1: fix sync of shot B3)
    E->>E: plan -> variety gate (code 0)
    E->>S: REPORT re: ENTRY 12 + gate printout
    S->>O: "Render chapter 2 v4? render id 3f9a..."
    O->>E: "Yes, render 3f9a" (in the owner's own words)
    E->>E: render -> fade gate -> mux gate
    E->>S: REPORT: frames, loudness, what was NOT checked
    V-->>E: approved narration package (read-only)
```

Rules of the channel:

- Files are the record; chat messages carry a path and a one-line summary.
- Orders and reports are append-only and numbered; reports cite the entry they answer.
- An agent's message is never consent. If an agent forwards an approval, it quotes the owner's words,
  and the receiving agent still verifies them before a render, download or paid operation.
- When two roles disagree on an artistic point, they bring one joint recommendation to the owner.
