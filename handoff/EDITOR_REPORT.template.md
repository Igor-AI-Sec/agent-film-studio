# EDITOR → SUPERVISOR: reports (<project>)

File rules: append only; each report cites the entries it answers; numbers come from tools, not from
memory. Every report ends with "Not checked".

---

## REPORT <n> — <YYYY-MM-DD> — re: ENTRY <m>

**Status:** <done | partly done | blocked> — <one sentence>

### Item by item
| Order | Status | What changed | Evidence |
|---|---|---|---|
| <m>.1 | done | <change> | <frames / gate output / measurement> |
| <m>.2 | blocked | <why> | <what is needed> |

### Gates
```
<printout of the gate(s), including the final line with the exit code>
```

### Render (only if the owner consented)
- Consent: "<owner's words>" (<date>), render id `<id>`
- Output: `<relative path>` — <frames> frames / <duration> s / <resolution> / <fps>
- Audio: <duration> s, integrated <LUFS>, true peak <dBTP>, clipping <count>
- Black segments: <list or "none ≥ 0.1 s">
- Mux gate: <exit code>; video packets identical to master: <yes/no>

### Deviations
<anything done differently from the order, and why>

### Not checked
<e.g. "did not watch at real-time speed", "did not listen to the full mix">

### Decisions needed from the owner
1. <question with timecode and link>
