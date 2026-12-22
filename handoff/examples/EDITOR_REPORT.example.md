# EDITOR → SUPERVISOR: reports (EXAMPLE — fictional film "The Lighthouse Relief")

> Everything in this file is invented to show the format.

---

## REPORT 1 — 2026-03-03 — re: ENTRY 1

**Status:** plan v4 done; waiting for render consent.

### Item by item
| Order | Status | What changed | Evidence |
|---|---|---|---|
| 1.1 | done | wave impact keyed to the word "storm" (12.40 s), impact frame F371 = 12.37 s | frame list F366–F376 |
| 1.2 | done | K5 replaced by a shadow reenactment: keeper lowers the relief boat (`shadow_reenact`) | gate printout below |
| 1.3 | done | R1 now 3.6 s (K4 shortened from 8.6 s to 6.8 s) | shot list v4 |

### Gates
```
VARIETY GATE: ch2_plan_v4.json | 14 shots, 80.4 s
  OK     R0 schema: every shot has id, start, end, kind, technique, hands
  OK     R0t timeline: no gaps, overlaps or repeated ids
  OK     R1 real material share: 14.2% of time (11.4 s, 4 shots); minimum 5.0%
  OK     R2 real material by third: start 3.6 s, middle 4.7 s, end 3.1 s
  OK     R3 longest run without real material: 19.9 s (31.6-51.5 s); maximum 180 s
  OK     R4a kinds: 5: ANIM 35%, 3D 21%, MAP 18%, PHOTO 14%, SHADOW 11%; minimum 3
  OK     R4b dominant kind: ANIM 35.4%; maximum 90.0%
  OK     R5 same technique twice in a row: none
  OK     R6 real shots have a file or candidate: all 4 real shots
  OK     R7 graphic techniques: 3: ANIM (K1, K3, K4, K6); MAP (K2, M1); SHADOW (K5); minimum 3
  OK     R8a hands share: 11.3% (9.1 s: K5); maximum 20.0%
  OK     R8b hands in two consecutive shots: none
RESULT: CODE 0, plan passes
```

### Render
Not started — waiting for the owner's consent (see ENTRY 1, consent status).

### Deviations
None.

### Not checked
The plan was checked by the gate only; no frames rendered yet.

### Decisions needed from the owner
1. Render chapter 2 v4 (render id `7c1e9a`, 720p preview, ~6 min on this laptop)?

---

## REPORT 2 — 2026-03-05 — re: ENTRY 2

**Status:** render done; mux blocked by the fade gate on one item.

### Item by item
| Order | Status | What changed | Evidence |
|---|---|---|---|
| 2.1 | blocked | `fade_gate.py` code 1 on `bed_harbour` | printout below |
| 2.2 | done | gull ambience −2 dB at 30–36 s | −31.8 → −33.8 dBFS in that window |

### Gates
```
Fade gate: bed.wav (2 items, 48000 Hz, 80.40 s)
  bed_open 0.5-17.4 s bed: fade-in 1.33 s (req 1.00), fade-out 1.19 s (req 1.00), level -32.0 dBFS
  bed_harbour 18.0-41.4 s bed: fade-in 1.08 s (req 1.00), fade-out 0.48 s (req 1.00), level -30.8 dBFS
FAIL: bed_harbour: fade-out heard in 0.48 s, required >= 1.00 s (measured >= 0.60 s)
RESULT: CODE 1, 1 failure(s)
```

### Render (owner consented)
- Consent: "Yes, render chapter 2 v4, render id 7c1e9a, one render only." (2026-03-04)
- Output: `renders/ch2_v4/ch2_v4_master_720p.mp4` — 2,412 frames / 80.400 s / 1280×720 / 30 fps
- Black segments: none ≥ 0.1 s
- Mux: **not done** — blocked by the fade gate (no audio in the master, by design)

### Not checked
Did not watch at real-time speed; the mix was measured, not listened to.

### Decisions needed from the owner
1. `bed_harbour` stops in 0.48 s at 41.4 s, right after "and then — silence". Keep the hard stop (needs a
   gate exception with an entry number) or lengthen the fade to 1.2 s?
