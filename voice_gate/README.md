# Voice consent gate

The AI voice is the only step that spends money through someone else's API. This script stands in front of
it, so an agent can't spend anything until I approve one exact plan.

It's switched off, and there's nothing here that could connect to a real service: no keys, no addresses, no
network code. You only get `DisabledTransport`, which always refuses, and `MockTransport`, which is a fake
one for tests.

## Why it exists

The other gates came after mistakes. This one was there from the start, because it guards paid actions. It
has to stop three things:

1. **Spending without a yes for this plan.** A general "go ahead", an old approval or a message from
   another agent isn't enough.
2. **Spending twice on one yes.** Nothing is retried automatically, and a used approval can't be used again.
3. **Spending when nobody knows the state of the account.** That means things like overage billing, auto
   top-up, a key without a credit limit, or a plan or voice without a commercial licence. If any of these
   is true or unclear, the gate refuses.

## Flow

```mermaid
flowchart TD
    A[approved script] --> B[dryrun: chunks, characters,<br/>model, voice, estimate]
    B --> C[plan.json with plan_id]
    C --> D{owner writes<br/>APPROVE plan_id max-chars N}
    D -- no --> X([nothing happens])
    D -- yes --> E{execute: every check}
    E -- any check fails --> R([REFUSED, nothing spent,<br/>approval not used])
    E -- all pass --> F[ledger: plan_id CONSUMED]
    F --> G[send each chunk once]
    G -- error / incomplete --> S([STOP, report, no retry])
    G -- ok --> H[audio + alignment + manifest,<br/>never overwritten]
```

Checks in `execute`, in order:

| # | Check | Refuses when |
|---|---|---|
| 1 | plan integrity | the plan file was edited after `dryrun` (`plan_id` no longer matches its content) |
| 2 | script integrity | the script or any chunk changed after planning |
| 3 | consent | `--approve` is not exactly the `plan_id` |
| 4 | ceiling | `--max-chars` is below the plan's characters |
| 5 | compatibility | the model × endpoint pair is not confirmed (or explicitly overridden by the owner with a reason) |
| 6 | single use | the `plan_id` was already used (it's in `consumed/` or `LEDGER.jsonl`) |
| 7 | limits | above the limit per request, per sample / run or per day (a request that failed still counts); a limit that isn't a whole number above 0 |
| 8 | account confirmations | any flag not literally `true`, free, trial or unknown tier, expired or valid > 7 days, wrong model / voice / settings / script hash, credits or key limit below the estimate |
| 9 | live switch | `LIVE_ENABLED.json` missing, issued for another `plan_id`, unsigned, or expired |
| 10 | transport | the transport is not live (always the case in this repository) |

Only after all ten pass is the approval consumed — **before** the first request, so a crash mid-run can
never turn one approval into two runs.

## Files

| File | What |
|---|---|
| [`voice_gate.py`](voice_gate.py) | plan, checks, ledger, transports, CLI |
| [`config.example.json`](config.example.json) | placeholder model, endpoint, voice reference, limits |
| [`confirmations.example.json`](confirmations.example.json) | the owner's account checklist; ships with every flag `false`, so it fails closed |
| [`tests/test_voice_gate.py`](tests/test_voice_gate.py) | 36 offline tests |

Files the owner creates in a working folder and that are never committed: `CONFIRMATIONS.json`,
`LIVE_ENABLED.json`, `LEDGER.jsonl`, `consumed/`, run folders.

## Usage

First create `script.md` with a few sentences in it. The commands copy the example confirmations file for you.
`dryrun` prints the `plan_id` and the number of characters you need for `execute`.

```sh
cp voice_gate/confirmations.example.json CONFIRMATIONS.json
python voice_gate/voice_gate.py dryrun --script script.md --config voice_gate/config.example.json --out plan.json
python voice_gate/voice_gate.py show --plan plan.json
python voice_gate/voice_gate.py execute --plan plan.json --script script.md --approve <plan_id> --max-chars <N> --workdir work --confirmations CONFIRMATIONS.json
python -I -m unittest discover -s voice_gate/tests -v
```

`execute` refuses, with exit code 1:

```
REFUSED: confirmation 'pay_as_you_go_disabled' is not literally true (missing, false or ambiguous)
```

That's what should happen, because every flag in the example file is `false`. Without the file you get
`USAGE ERROR` and exit code 2. And even with every flag confirmed it still refuses, because there's no
`LIVE_ENABLED.json` and no real connection in this repository.

## Keys

The owner creates the key, scopes it to text-to-speech, and gives it its own credit limit at the
provider. An agent never opens, prints, copies or stores it. A real transport (not included) would read
it from the environment in memory only, for an approved operation, and every error passes through
`redact()` before it is written anywhere.

## Honest limits

A manual confirmation from the billing panel describes the account at the moment it was checked; settings
can change later, and the key's credit limit is enforced by the provider, not by this code. The gate
refuses when something cannot be confirmed and limits what it will send itself, but it does not replace
checking the invoice.

The script counts the characters that came back. It doesn't check that they are the right words, so listen to
the audio.

The ledger lives in the work folder, so always use the same one. With a new folder the script forgets which
approvals were used and how much was sent today.

The approval is only an argument in a command and a file, so the script doesn't know who typed it. What stops
an agent from approving its own plan are its rules and the permission prompts in Claude Code. If you need more
than that, keep the key and `LIVE_ENABLED.json` somewhere the agent has no access to, and run `execute`
yourself.
