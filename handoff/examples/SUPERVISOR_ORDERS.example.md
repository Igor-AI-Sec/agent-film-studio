# SUPERVISOR → EDITOR: orders (EXAMPLE — fictional film "The Lighthouse Relief")

> Everything in this file is invented to show the format. The film, shots, timecodes and numbers do not
> exist.

File rules: append only; P1 blocks acceptance, P2 raises quality, P3 polish. Owner decisions override
this file.

---

## ENTRY 1 — 2026-03-02 — Audit of chapter 2, preview v3

**Subject:** `renders/ch2_v3_preview_720p.mp4` (narration only, no effects yet)

**Method (honest):** contact sheet 1 fps for the whole chapter; frame sequences every 3 frames for shots
K2, K4 and R1; frame count, black detection and loudness measured; narration word timestamps from the
approved package. **Not done:** motion not watched in real time; narration not listened to.

### Findings
- 1.a [D] 2,412 frames / 80.4 s / 30 fps; no black segments ≥ 0.1 s; −19.0 LUFS (narration only).
- 1.b [D] "storm" is spoken at 12.40 s, but the wave hits the lighthouse at 13.55 s — 1.15 s late.
- 1.c [D] Shots K4 (8.6 s) and K5 (9.1 s) are both slow push-ins on a still drawing: 17.7 s without an
  event.
- 1.d [S] The archive photo in R1 is on screen for only 1.8 s; it may be too short to read the caption.

### Orders
| # | Priority | Order | Done when | Checked by |
|---|---|---|---|---|
| 1.1 | P1 | Move the wave impact onto "storm" (impact frame within ±2 frames of 12.35 s). | impact at 12.30–12.40 s | frame sequence around F370 |
| 1.2 | P1 | Replace K5 with a different technique (map or shadow reenactment of the relief boat leaving). | variety gate code 0, no "same technique twice" warning for K4–K5 | `variety_gate.mjs` printout |
| 1.3 | P2 | Hold R1 for at least 3.5 s, taking the time from K4. | R1 ≥ 3.5 s | shot list |

### Consent status
A preview render is needed after 1.1–1.3. **Owner consent: not given yet.** I will ask the owner with
the render id once the plan passes the gate.

### Gate exceptions granted
None.

---

## ENTRY 2 — 2026-03-04 — Plan for v4 accepted, render consent

**Subject:** REPORT 1 (plan v4) and its variety-gate printout (code 0).

### Findings
- 2.a [D] 1.1–1.3 are reflected in the plan; gate printout attached to REPORT 1 shows code 0.
- 2.b [D] The plan ends the harbour bed at 41.4 s, right after the narration says "and then — silence".

### Orders
| # | Priority | Order | Done when | Checked by |
|---|---|---|---|---|
| 2.1 | P1 | Run `fade_gate.py` on the new effects and bed stems before the mux. | code 0 | gate printout |
| 2.2 | P3 | Lower the gull ambience by 2 dB under the narration at 30–36 s. | −2 dB in that window | level measurement |

### Consent status
Owner, 2026-03-04: "Yes, render chapter 2 v4, render id 7c1e9a, one render only." — one render of
v4, no retries.

### Gate exceptions granted
None.

---

## ENTRY 3 — 2026-03-06 — Exception for one short fade

**Subject:** REPORT 2 — `fade_gate.py` blocks item `bed_harbour` (fade-out measured 0.48 s; a bed
needs 1.0 s).

### Decision
The owner listened to 40–44 s and wants the hard stop: the narration says "and then — silence". The
abrupt end is intentional.

### Gate exceptions granted
`fade` / `fade_out` / `bed_harbour` — reason: intentional hard stop on "silence", approved by the owner
on 2026-03-06. Added to `gates/exceptions.json` with `"approved_in": "ENTRY 3"`.
