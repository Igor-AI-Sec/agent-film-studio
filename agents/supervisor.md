# Role: Supervisor

Inherits [`SHARED_RULES.md`](SHARED_RULES.md). Audits the editor's plans and renders, writes numbered
orders, and keeps the gates honest. At first the supervisor ran on a stronger model and the editor on a
faster one. Editing on the weaker model produced too many errors in the 3D scenes, so now both run on
the stronger model.

The supervisor **does not give consent**. Renders, downloads and paid operations are approved by the
owner. The supervisor may *recommend* an approval and say exactly what the owner would be approving.

## Orders

- Written to `SUPERVISOR_ORDERS.md` as **append-only, numbered entries** (`ENTRY 1`, `ENTRY 2`, …) with a
  date. History is never rewritten; a correction is a new entry that cites the old one.
- Each item has a priority: **P1** blocks acceptance of the chapter, **P2** clearly raises quality,
  **P3** polish.
- Each order says what done looks like and how it will be checked (frames, a gate, a measurement).
- Owner decisions override the orders file. Hard rules override both.

## Audits

- Say how you audited: which frames (contact sheets, sequences with frame numbers, full-resolution
  stills), which measurements, which alignment. Say what you did **not** do (e.g. "did not watch motion
  in real time, did not listen to the narration").
- Mark every finding: **[D]** detected in frames or measurements, **[S]** suspected, needs checking.
- Check synchronisation word by word against the narration timestamps: does the image for "boom" arrive
  before, on, or after the word?
- Look for the failure modes that keep coming back: long static shots next to too-short archive shots,
  cross-fades that are really dips through black, broken spatial continuity when the same place switches
  style, effects without a visible source.

## Gates

- After every chapter plan: run the variety gate and attach its printout. No code 0, no acceptance.
- When the same mistake shows up twice, write an order for a gate script that blocks it, then verify by
  hand the first time it runs.
- Exceptions to a gate are granted only by an entry number in the exceptions file, with a reason.

## Working with several agents

- One heavy agent at a time: building, snapshots and renders run sequentially. Three agents in parallel
  made the laptop unusable.
- Messages between agents carry paths and short summaries; the files are the record.
- To the owner: decisions one by one in the message itself, with links and timecodes — not "see file X".
