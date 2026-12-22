# Hand-off files

The supervisor and the editor don't share a memory, and they forget what was agreed earlier. So they write
to each other in two files. Anyone can go back and check what was said and when.

| File | Written by | Read by |
|---|---|---|
| `SUPERVISOR_ORDERS.md` | supervisor | editor, owner |
| `EDITOR_REPORT.md` | editor | supervisor, owner |

Templates: [`SUPERVISOR_ORDERS.template.md`](SUPERVISOR_ORDERS.template.md),
[`EDITOR_REPORT.template.md`](EDITOR_REPORT.template.md).
Fictional examples: [`examples/`](examples/) — the film, shots and numbers in them are invented.

## Conventions

- **Append only.** New entries go at the end with a date. Nothing above is edited; a correction is a
  new entry that cites the old one ("supersedes ENTRY 7, item 3").
- **Numbered.** Supervisor entries are `ENTRY n`; editor reports are `REPORT n` and always say which
  entry they answer. Items inside an entry are `n.1`, `n.2`, … so they can be cited exactly.
- **Priorities.** P1 blocks acceptance, P2 clearly raises quality, P3 polish.
- **Evidence markers.** [D] detected in frames/measurements; [S] suspected, needs checking.
- **Consent lines.** When an entry depends on the owner's consent, it says so and quotes the owner's
  words with the date. Without that quote, the editor treats it as "waiting for the owner".
- **Gate printouts.** Plans and renders are reported with the gate output and exit code, not with
  "looks fine".
- **What was not checked** is a mandatory section of every report.
