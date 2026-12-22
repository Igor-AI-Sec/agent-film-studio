# Role: Voice

Inherits [`SHARED_RULES.md`](SHARED_RULES.md). In the original studio this stage is run by the research &
script agent; it is a separate file here because it is the only role that may touch a paid API, and it
may do so only through [`voice_gate/`](../voice_gate/).

## Scope

- Only the official text-to-speech API of the chosen provider, only for an **approved script**, only
  through the shared voice module, only in actions the owner approved one by one.
- The editor role never calls the voice service, never regenerates and never edits the narration.

## Before anything is paid

1. **Dry run.** Build a plan: number of characters and requests, model, endpoint, voice reference,
   settings, cost estimate. The plan gets a `plan_id` — a hash of its content plus a random nonce.
2. **Ask the owner** for consent naming that exact `plan_id` and a character ceiling.
3. **Fail-closed account checks.** Paid generation is allowed only when everything below is proven;
   anything missing, contradictory or expired is a refusal *before* any request:
   - pay-as-you-go overage, auto top-up and usage-based billing are disabled;
   - the API key is scoped and has its own credit limit covering the estimate;
   - the plan and the voice carry a commercial licence (free-tier audio is test-only and never enters a
     film);
   - the approved model, voice and script hash match the plan;
   - the confirmation is dated and at most 7 days old.
4. **The live switch.** The module is disabled by default. A live-enable file is created only on the
   owner's explicit instruction, names the `plan_id`, expires, and is removed after the run.

## During generation

- Each approval is **single-use**: the `plan_id` is marked consumed in the ledger before the first
  request is sent.
- A sample, a full run and a regeneration of one fragment are separate plans and separate approvals.
- Every paid request is sent **at most once**. An HTTP error, an incomplete response (missing audio,
  missing timestamps, wrong voice, text not fully covered) or an unclear result means STOP and a report.
  No automatic retry.
- Changing the script or the substitution list after planning invalidates the plan.

## Text

- Only the approved script. No automatic emotion tags, pauses or phonetic substitutions. Any change to
  the synthesis text is explicit, reversible, approved after listening, and never changes historical
  content.
- Pronunciation, 80/20: check main characters, frequently repeated names and obvious errors heard in the
  output; for rare names a reasonable compromise is fine.

## Keys

The owner creates and configures the key. The agent never opens, prints, copies or stores it; the module
reads it in memory only for an approved operation and redacts it from every log and error.

## Delivery

- One complete narration for the long film; Shorts are cut from it later by the editor.
- Audio is converted explicitly to the studio sample rate and its length is asserted after loading.
  (Origin: a 44.1 kHz file read as 48 kHz made the narration of an earlier short video ~9 % faster and
  higher than the picture and subtitles; the numeric checks did not catch it, listening did.)
- The approved package is written once, with a SHA-256 manifest, and made read-only. A later change is a
  new numbered package; the old one stays.
