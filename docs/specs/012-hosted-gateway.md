# Spec 012: Hosted gateway, audit log and local-only mode

**Status:** Draft. The owner decided Q1–Q12 (§6), the second review's should-fix items 1 and 2, and the fixes for the third and fourth reviews.
**Builds on:** spec 011 (redaction), spec 010 (personal context), spec 005 (logging). This completes Milestone 3 apart from embeddings.

## 1. Goal

Spec 011 turns Tier 0 text into Tier 1 text and back, but nothing sends Tier 1 anywhere yet. Every hosted feature in Milestones 4–7 needs a hosted model. This spec builds the **one way out of the machine to a hosted model**, and the two controls `PROJECT.MD` §8 puts on it:

- **The gateway** is the only code that calls a hosted model. It redacts the person's text itself, sends only Tier 1 text and Tier 2 numbers, re-hydrates the reply, and fails closed.
- **Local-only mode** switches hosted calls off: for everyone, from the server's settings, or for one person, from their own settings.
- **The audit log** records every hosted call and every blocked attempt on this machine, and the person can read it.

> A feature asks the gateway to reflect on *"Ana criticised my report at Deloitte again."* The gateway checks local-only mode, writes an audit row, sends *"[PERSON_1] criticised my report at [ORG_1] again."* with Lumen's instructions, and gets back *"It sounds like [PERSON_1]'s feedback at [ORG_1] stung."* The person sees *"It sounds like Ana's feedback at Deloitte stung."*, and their audit log shows that one Tier 1 text left the machine, when, for which feature, and to which model.

It also answers the question spec 011 left open (§2.4 there): **how tolerant re-hydration must be** of the ways a hosted model rewrites placeholders, measured on real replies to synthetic text.

### Non-goals
- **Any feature that uses the gateway.** The first caller arrives with Milestone 4's orchestration. This spec ships the gateway, its controls and their screens, and no feature calls it yet (Q2).
- **The input safety gate and the output safety check.** These are Milestone 4.
- **Exchanges longer than one call** (Q8). Spec 011 keeps the pseudonym map for one exchange. Here one exchange is one call, so a conversation that keeps placeholders stable across turns is designed with the first conversational feature.
- **Streaming, tool use, and caching on the provider's side.**
- **Embeddings and pgvector,** still waiting for journal entries (Milestone 5).
- **Spending limits** (Q10). Token counts are recorded, nothing is capped.

## 2. Decisions

### 2.1 The gateway is the only way out

- **`lumen.privacy.hosted`** holds `HostedGateway`, following `PROJECT.MD` §15's plan for `lumen.privacy`. Nothing else in Lumen imports the hosted client.
- **The gateway redacts the text itself** (Q3). A feature passes the person's Tier 0 text and the gateway calls `Redactor.pseudonymize`, so no caller can forget, or send the wrong text. One call is one exchange, so the pseudonym map is created and dropped inside the call, as spec 011 §3 requires.
- **What a feature can pass is typed:**
  - `text`: the person's Tier 0 text, which is always redacted.
  - `numbers`: Tier 2 values, as a mapping from Lumen-defined keys (an enum) to numbers. The keys are Lumen's own words, so no person's text can travel as a key.
  - `instructions`: a prompt loaded from a `prompts/` file by a loader that is the only way to build the type (CLAUDE.md "Where prompts live"). So the instructions are always Lumen's text, never the person's.
  - `feature`: an enum value naming the caller, recorded in the audit log.
  - `owner`: the user's ID. The gateway passes it to the redactor and the audit log, and it never reaches the provider or `EventLog`.
- **Personal context is used for redaction only.** The gateway passes it to `Redactor.pseudonymize` so known names are always replaced. The context itself is never sent (spec 010 Q5).
- **The order of one call:**
  1. Check what blocks the call, fresh on every call, **in this order, stopping at the first that applies:** the server's `LOCAL_ONLY_MODE` (`local_only`), then the API key (`not_configured`), then the person's local-only setting (`local_only`). The two checks that need no database come first, so a server that forces local-only, or has no key, never reads the person's settings, and a failed read there can't turn into `storage_failed`. Write a final audit row with that outcome and stop.
  2. Redact the text. The last check from spec 011 §2.2 runs inside `pseudonymize`. If redaction fails, write a final audit row with outcome `redaction_unavailable` and stop.
  3. Write the audit row with outcome `sending`, the Tier 1 text, the Tier 2 numbers and the placeholder counts (§2.4), and **commit it in its own transaction.** **No audit, no call:** if the row can't be written or committed, nothing is sent. So whatever leaves the machine is already recorded, word for word, and no rollback later can remove that record. No transaction stays open during the call, so no database connection is held for up to 60 seconds.
  4. Send it to the hosted client (§2.2).
  5. Re-hydrate the reply. Only placeholders the gateway issued are mapped back; how tolerant this is gets decided in PR 2 (§2.5).
  6. Update the audit row with the outcome, the token counts and the duration, **in a new transaction.** If this update fails, the person still gets the reply, because the text that left is already recorded; the row stays `sending`.
- **It fails closed, every way.** Every failure raises `HostedUnavailableError` with a reason, an enum:
  - `local_only` and `not_configured` (step 1);
  - `redaction_unavailable` (step 2);
  - `storage_failed`: reading the person's settings or personal context fails, or the step 3 row can't be written;
  - `provider_failed`: a provider error or timeout;
  - `bad_reply`: a reply with no text, or one that doesn't match the provider's documented shape.

  The audit row records the same reason, **except `storage_failed`, which writes no row:** the database is what failed, so the gateway doesn't try it again. Nothing has been sent at that point (steps 1–3), so there's nothing that left the machine to record. The `hosted_call` event in `EventLog` still records the outcome (§2.4).

  **If the final row of a blocked attempt can't be written** (`local_only`, `not_configured` or `redaction_unavailable`), the gateway still raises that original reason, not `storage_failed` (Q12). It's the real reason no call happened, and it tells the person what to do, such as turning local-only off. Nothing is sent either way, so no record of anything that left is lost. The `hosted_call` event records the original reason.

  The error holds no message text and is raised with no `__cause__` or `__context__`, as spec 011 does for `RedactionUnavailableError`, because a provider's exception can quote the request. The gateway never retries, never falls back to another provider, and never sends the text unredacted. The feature then tells the person why, as spec 011 §2.3 promised.

### 2.2 The hosted client

- **`HostedModel` is a `Protocol`,** a real seam: the provider's client in production, a fake in tests. `complete(instructions: str, content: str) -> HostedReply` returns the reply's text and its input and output token counts.
- **The provider is OpenAI and the model `gpt-6-luna`** (Q1, §6). The settings are `HOSTED_MODEL` and `HOSTED_API_KEY`. They replace the unused `OPENAI_API_KEY` and `MODEL_NAME` placeholders in `.env.example`, which spec 011 deferred to here.
- **The network controls follow `lumen.privacy.local_model` where they apply:** HTTPS only, to the provider's fixed address; no redirects; `trust_env=False`, so proxy variables are ignored; TLS verified; a 60-second timeout; no retries. The API key is read from settings and never appears in a log, an error message or a `repr`.
- **The address and the trusted certificates can be passed in for tests only.** Production always uses the provider's address, a constant in the client, and the system's certificates. Tests pass a local HTTPS server and its test CA, so the controls are checked against a real connection.
- **Only `lumen.privacy.hosted` imports the hosted client,** and a test enforces it, as CLAUDE.md's rule for `lumen.privacy.local_model` does for the local model.
- **No API key means hosted calls are unavailable** (`not_configured`), decided before any network call.
- **The client uses `httpx2`** rather than OpenAI's SDK (Q4): it's already Lumen's HTTP client, and these controls are then visible in one place and tested the same way as the local model's.
- **The provider's terms on keeping and training on API data** are checked and recorded in this spec before PR 2 sends anything, even synthetic text (Q1).

**OpenAI's terms, as checked on 2026-12-05** (before anything was sent; the owner accepted them for PR 2 and for the Privacy page's wording):
- **No training by default.** "As of March 1, 2023, data sent to the OpenAI API is not used to train or improve OpenAI models (unless you explicitly opt in to share data with us)" ([Data controls](https://developers.openai.com/api/docs/guides/your-data); [Enterprise privacy](https://openai.com/enterprise-privacy/), updated 2026-01-08). The opt-in is through feedback mechanisms, which Lumen never uses.
- **Abuse-monitoring logs for up to 30 days, on every endpoint:** "retained for up to 30 days, unless longer retention is required by law, or is reasonably necessary to protect our services or any third party from harm" (Data controls). Access is limited to authorized employees and "specialized third-party contractors … solely to review for abuse and misuse" (Enterprise privacy), and content may run through automated safety classifiers.
- **Stored application state depends on the endpoint.** The Responses API keeps it for 30 days by default; Chat Completions is listed with none, apart from short-lived audio output and prompt-cache exceptions (Data controls). **So Lumen uses Chat Completions and sends `"store": false` on every call.**
- **Zero data retention needs OpenAI's prior approval** through its sales team, for a qualifying use case. It isn't available to a personal project, so it isn't assumed.
- **Not confirmed:** a third-party report that OpenAI requires 30-day retention for its most capable models even under zero retention. OpenAI's pages don't say it, and `gpt-6-luna` isn't named; they reserve the right to make specific models ineligible for zero retention for specific customers, with notice ([Zero data retention for frontier models](https://openai.com/index/offering-zero-data-retention-for-frontier-models), 2026-08-19). It doesn't change Lumen's position, since Lumen has no zero retention to lose.
- **What it means for Lumen:** Tier 1 text, redacted but still about feelings and health, may be kept by OpenAI for up to 30 days and reviewed if flagged for abuse; it isn't used for training. The pseudonym map and re-hydration never leave the machine. The Privacy page says this before a person turns local-only off. A change in these terms is a reason to check them again before the next measured run.

### 2.3 Local-only mode

- **Two switches,** both checked on every call:
  - **`LOCAL_ONLY_MODE`** in the server's settings, already in `.env.example`, forces local-only for everyone when `true`.
  - **The person's own setting,** stored per user.
  A hosted call happens only when the server allows it and the person has turned local-only off.
- **A new person starts in local-only mode** (Q5). Turning it off is a choice they make after reading what leaves the machine, what doesn't, and that redaction is best-effort.
- **Storage:** a new table `user_settings` (`user_id` as the primary key, `local_only` defaulting to `true`, `updated_at`), with forced RLS, a `user_isolation` policy and explicit grants (`SELECT`, `INSERT`, `UPDATE`), as CLAUDE.md requires. It isn't a column on `users`, because `lumen_app` doesn't touch `users`.
- **No row means local-only.** Sign-up runs as `lumen_auth`, which doesn't touch user-data tables, so a new person has no row. The first `PUT` creates it, as an upsert under RLS.
- **API:** `GET /api/settings/privacy` returns `{"local_only": true, "server_local_only": false}`. `PUT /api/settings/privacy` with `{"local_only": false}` changes the person's setting. When the server forces local-only, `PUT` still saves the person's choice, and the page says the server overrides it.
- **The web app** gets a "Privacy" page linked in the header (Q6). It holds the switch, the explanation, and the audit log (§2.4).

### 2.4 The audit log

- **A new table `hosted_calls`,** with forced RLS and a `user_isolation` policy like every user-data table. **`lumen_app` can't rewrite or delete the record:** it gets `SELECT` and `INSERT`, and `UPDATE` only on `outcome`, `input_tokens`, `output_tokens` and `duration_ms`. There's no `DELETE`; rows go only with the account. A row holds:
  - `id`, `user_id`, `started_at` (UTC);
  - `feature` and `outcome` (both enums; the outcome is `sending`, `sent`, or one of the reasons in §2.1 other than `storage_failed`, which never reaches the table);
  - `provider` and `model`;
  - the placeholder counts per type, such as `{"PERSON": 2, "ORG": 1}`;
  - `input_tokens`, `output_tokens` and `duration_ms`, when known;
  - `sent_text`: **the Tier 1 text exactly as sent** (Q7), so the person can see what left, word for word. The Tier 2 numbers sent are stored with it.
- **The reply isn't stored,** and neither is the person's original text or the pseudonym map.
- **A row is written before anything is sent,** with the text, and updated afterwards (§2.1). A crash in between leaves `sending`, which is honest: the text may or may not have reached the provider, and the row shows exactly what it was. Blocked attempts (`local_only`, `not_configured`, `redaction_unavailable`) are written once, as final rows, with no text. If that write fails, the attempt has no row, and the error keeps its original reason (§2.1, Q12).
- **Rows are kept until the account is deleted** (Q9), through `ON DELETE CASCADE`. Exporting and deleting them is Milestone 9's export and delete work.
- **The person can read it:** `GET /api/hosted-calls` returns their rows, newest first, 50 at a time, ordered by `(started_at, id)` so rows with the same time are never skipped or repeated. Each page gives an opaque `next` cursor for the following one. Times are UTC, in ISO 8601. The Privacy page lists them with the time, the feature, the outcome and the text sent.
- **`EventLog`** gets one allowlisted event, `hosted_call`, with the feature, the outcome and the duration, for every call, `storage_failed` included. No user ID, no text, no token counts (CLAUDE.md "Logging").

### 2.5 Re-hydration tolerance (PR 2)

Spec 011 left this to real replies: re-hydration maps back exactly `[PERSON_1]`, and a hosted model may write `Person 1`, `[person_1]` or `PERSON_1`, drop a placeholder, or invent `[PERSON_9]`.

- **Measured on synthetic text only:** the redaction evaluation set's `dev` entries, pseudonymized, sent with a short reflective prompt. They are public and invented, so nothing real leaves the machine.
- **Counted per reply:** exact placeholders, each kind of variant, placeholders invented, and placeholders the reply dropped. Every run's output is saved, as for every measured prompt.
- **The rule follows the data.** If no variant appears in the run (Q11), exact matching stays. Otherwise, the rule accepts only the variants seen, and only for placeholders the gateway issued. An unmatched variant is left as written; it never guesses. Dropped placeholders are reported; they need no rule, because nothing is left to map back.
- **The measurement names the model.** Like spec 011's `measured_prompt.json`, a record holds the model it was measured on, and a test fails when `HOSTED_MODEL` changes until it's measured again.
- **The run uses the gateway's real path** with a test user, an empty personal context and audit rows in the test database, so the measurement also checks the path end to end.
- **The measurement prompt is a prompt,** so PR 2 follows CLAUDE.md "Prompts": frame it, ask the owner, then write it.

### 2.6 Delivery: two PRs

1. **PR 1, no network:** the local-only switches with the settings API and the Privacy page, the audit table with its API and list, the gateway with a fake `HostedModel`, and the `.env.example` cleanup.
2. **PR 2, the provider:** the hosted client and its network controls, the provider's data terms recorded here, and the re-hydration measurement and its rule.

## 3. Acceptance criteria

**PR 1** (fake hosted model, fake detector as in spec 011)

- **AC-1 (what is sent and shown):** with local-only off and the detector finding Ana as `PERSON` and Deloitte as `ORG`, asking about *"Ana criticised my report at Deloitte again."* sends the fake model exactly *"[PERSON_1] criticised my report at [ORG_1] again."* with the loaded instructions. The fake's reply *"It sounds like [PERSON_1]'s feedback at [ORG_1] stung."* comes back as *"It sounds like Ana's feedback at Deloitte stung."* The audit row has outcome `sent`, the feature, `{"PERSON": 1, "ORG": 1}`, the fake's token counts, and `sent_text` equal to the Tier 1 text.
- **AC-2 (local-only, the person's switch):** with the person's local-only on, the call raises `HostedUnavailableError(local_only)`, the fake model receives nothing, and the audit row has outcome `local_only` and no `sent_text`.
- **AC-3 (local-only, the server's switch):** with `LOCAL_ONLY_MODE=true` and the person's switch off, the result is the same as AC-2.
- **AC-3b (the order of step 1):** with `LOCAL_ONLY_MODE=true` and a settings read that would fail, the call raises `local_only` and the person's settings are never read. With no API key and the person's local-only on, the call raises `not_configured`. With `LOCAL_ONLY_MODE=true` and no API key, the call raises `local_only`.
- **AC-4 (read fresh):** turning local-only on through `PUT /api/settings/privacy` blocks the very next call, with no restart.
- **AC-5 (a new person):** `GET /api/settings/privacy` for a new person returns `{"local_only": true, ...}` (per Q5).
- **AC-6 (redaction unavailable):** with the detector failing, the call raises `HostedUnavailableError(redaction_unavailable)`, nothing is sent, and the audit row says so.
- **AC-7 (provider failure):** with the fake model timing out, the call raises `HostedUnavailableError(provider_failed)`, and the audit row has that outcome, the `sent_text` and a duration. With the fake returning a reply with no text, the reason is `bad_reply`. In both cases the error's message is empty and it has no `__cause__` or `__context__`.
- **AC-8 (no audit, no call):** with an audit log that fails to write the `sending` row, nothing is sent and the call raises `HostedUnavailableError(storage_failed)`. The same happens when reading the person's settings fails: nothing is sent, no audit row is written, and `EventLog` has one `hosted_call` event with outcome `storage_failed`.
- **AC-8b (the record survives the call):** with the real test database, and the gateway called inside a request transaction the test opens:
  - **While answering,** the fake model reads the audit log through a separate connection and **records what it saw.** It asserts nothing itself: an assertion inside `complete()` would become `provider_failed`, which is what the test expects anyway, so a missing row would still pass.
  - The fake then raises, and the call raises `HostedUnavailableError(provider_failed)`.
  - The test then **rolls back the request transaction,** as a failed request would.
  - **Afterwards it asserts:** the fake saw exactly one row, with outcome `sending` and the exact `sent_text`; and a fresh connection sees that row in full, with outcome `provider_failed`, the same `sent_text` and a duration.
- **AC-8c (a blocked attempt keeps its reason):** with an audit log that fails to write, each blocked attempt keeps its own reason, in two cases: with local-only on, the call raises `HostedUnavailableError(local_only)`; with the detector failing, it raises `HostedUnavailableError(redaction_unavailable)`. In both, the fake model receives nothing, no audit row exists, and `EventLog` has one `hosted_call` event with that same outcome.
- **AC-9 (personal context):** with a saved context naming Rosa, and a detector that misses her in the text, *"Rosa called."* is sent as *"[PERSON_1] called."*, and no word of the context is in what the fake receives.
- **AC-10 (RLS and grants):** another user can't read or change `user_settings` or `hosted_calls` rows, even as `lumen_app` with no filter, and both tables are in the test that every user-owned table is protected. As `lumen_app`, a person can't delete their own `hosted_calls` rows or change their `sent_text`.
- **AC-11 (the audit API):** a person's `GET /api/hosted-calls` returns only their rows, newest first, 50 per page, with `sent_text`. With 51 rows, two of them sharing the same `started_at` across the page boundary, the two pages together hold each row exactly once. Another user's rows never appear.
- **AC-12 (never logged):** the text holds two markers. One is an identifier the detector finds: it's in no table, no `EventLog` output, no error message, and not in what the fake receives. The other is an ordinary word: it's only in `hosted_calls.sent_text` and in what the fake receives. The `hosted_call` event has exactly the allowlisted fields.
- **AC-12b (only one way out):** a test fails if any module other than `lumen.privacy.hosted` imports the hosted client.
- **AC-13 (the page):** the Privacy page shows the switch and the audit list. Turning the switch off asks for confirmation. When the server forces local-only, the page says so.

**PR 2**

- **AC-14 (network controls):** against a local HTTPS test server and its test CA, the client refuses an `http://` address, fails closed on a redirect without following it, ignores `HTTPS_PROXY`, and rejects the server when its certificate isn't from the trusted CA. Without `HOSTED_API_KEY`, the gateway raises `not_configured` before any connection.
- **AC-15 (the key stays secret):** a provider error that echoes the request doesn't put the API key into an error message, a log or a `repr`.
- **AC-16 (measured):** the re-hydration run's saved output and counts are in this spec, and re-hydration's tests follow the rule they led to.

**Untested by justification:** the hosted model's replies, which PR 2 measures; the last check, already covered in spec 011.

## 4. Mutation check

A new `hosted` group in `make mutate`, because this is the path out of the machine:
- the person's local-only check removed or inverted, or the server's switch ignored
- local-only read once and cached
- step 1 reads the person's settings before checking the server's switch or the API key
- step 1 checks the API key before the server's switch
- the audit row written after sending, written without `sent_text`, or a failed write ignored
- the `sending` row and its update in one transaction, so the row isn't committed before the send
- a row written for `storage_failed`
- a failed write of a blocked attempt's row raised as `storage_failed` instead of its original reason
- the Tier 0 text sent instead of the Tier 1 text
- the personal context added to what is sent
- the reply not re-hydrated
- an outcome recorded as `sent` when the call failed
- the error raised with the provider's exception as its cause
- (PR 2) redirects followed, `trust_env` on, `http://` allowed, or certificates not verified

## 5. Delivery

1. This spec, with the owner's answers in §6.
2. The two PRs of §2.6, each with tests that fail first, fault injection, and an "Added during implementation" section here.
3. In PR 1:
   - `PROJECT.MD` §8 updated with the decisions, and §14 moving local-only mode from Milestone 9 to Milestone 3;
   - a CLAUDE.md line, next to the local-model rule: every hosted call goes through `lumen.privacy.hosted`.

## 6. Decisions

| # | Question | Decision |
|---|---|---|
| Q1 | Which hosted provider and model? | **OpenAI, with `gpt-6-luna`** (owner, 2026-12-05). It sits behind the `HostedModel` protocol, so it can change. Before PR 2 sends anything, even synthetic text, OpenAI's API terms on keeping data and training on it are checked and recorded here (§2.2). |
| Q2 | Ship the gateway with no feature calling it? | **Yes.** The first real caller is Milestone 4's orchestration. A demo feature now would be designed twice. PR 2's measurement exercises the real path end to end. (owner accepted, 2026-12-05) |
| Q3 | Does the gateway redact, or do callers pass already-redacted text? | **The gateway redacts.** No caller can forget it or pass the wrong text, and the pseudonym map lives exactly one call. (owner accepted, 2026-12-05) |
| Q4 | OpenAI's SDK, or `httpx2`? | **`httpx2`:** the same client and the same tested controls as the local model, and no new dependency. (owner accepted, 2026-12-05) |
| Q5 | Is local-only on for a new person? | **Yes.** Nothing leaves the machine until the person turns it off, after reading what leaves. This matches "full privacy" as the safe default. (owner accepted, 2026-12-05) |
| Q6 | Where do the switch and the audit log live in the web app? | **A "Privacy" page in the header,** next to Check-in, Overview and Personal context. Both are about what leaves the machine, so they belong together. (owner accepted, 2026-12-05) |
| Q7 | What does an audit row keep of the content? | **The Tier 1 text exactly as sent,** and the Tier 2 numbers. An audit that can't show what left isn't much of an audit. It's already redacted, stays on this machine under RLS, and is deleted with the account. Not the reply, the original text or the map. The alternative is counts only, which protects more but shows less. (owner accepted, 2026-12-05) |
| Q8 | One call per exchange for now? | **Yes.** A conversation that keeps placeholders stable across turns is designed with the first conversational feature (Milestone 5). (owner accepted, 2026-12-05) |
| Q9 | How long are audit rows kept? | **Until the account is deleted.** It's the person's record. Export and delete come with Milestone 9. (owner accepted, 2026-12-05) |
| Q10 | Any spending limit? | **Not in this spec.** Token counts are recorded per call, so a limit can be added later with real figures behind it. (owner accepted, 2026-12-05) |
| Q11 | When are placeholder variants rare enough to keep exact matching? | **When no variant appears in the run.** The dev split has 120 entries with 303 identifiers, so a 1% threshold would hinge on about three placeholders in a few replies: a threshold that small is noise. Any variant seen gets a rule, limited to issued placeholders, and a test with that exact form. (owner accepted, 2026-12-05) |
| Q12 | If the final audit row of a blocked attempt can't be written, which reason is raised? | **The original reason** (`local_only`, `not_configured` or `redaction_unavailable`), not `storage_failed`. It's why no call happened, and it tells the person what to do. Nothing is sent either way, so no record of anything that left is lost. Raised by the review of 97314de. (owner accepted, 2026-12-05) |


## 7. Added during implementation (for review)

### PR 1: no network

**Changes from the spec, confirmed by the owner (2026-12-05)**
- **`numbers` (Tier 2) isn't in PR 1.** No Tier 2 key exists yet, so the parameter and its column would only hold an empty mapping. They arrive with the first feature that sends numbers, with that feature's keys and a migration. §2.1 and §2.4 describe them; this defers them.
- **One feature value, `rehydration_measurement`,** for PR 2's measurement, which goes through the gateway's real path (§2.5). A feature that calls the gateway adds its own value, and a migration adds it to the database enum.
- **`.env.example` also loses the unused `LOCAL_MODEL_*` placeholders,** which a review listed as worth removing in the same cleanup.

**Decided in the code**
- **"No API key" is `model=None`.** The gateway takes the hosted client, or `None` when no key is set. `HOSTED_API_KEY` and `HOSTED_MODEL` are in `Settings` and `.env.example` now, and PR 2 builds the client from them. The app doesn't build a gateway yet, because nothing calls it (Q2).
- **A blocked row has no provider and no model,** as well as no text: nothing went to any model. A database check enforces it: a row has text exactly when it isn't blocked, and a provider and model exactly when it has text. So a row that reached `sending` can never be turned into a blocked one.
- **The duration** is measured with a monotonic timer. Rows that reached `sending` record it; blocked rows don't. The `hosted_call` event has one for every attempt.
- **The personal context is read in the same short transaction as the person's setting,** and only when local-only is off. A failed read of either is `storage_failed`.
- **When the step 6 update fails,** the reply is still returned, the row stays `sending`, and the `hosted_call` event records `sent`, the call's real outcome.
- **`lumen.privacy` doesn't import `lumen.api`.** The gateway takes a clock function and a `CallLog` protocol, which `EventLog` satisfies with its new `hosted_call` method.
- **`Instructions` can only come from `load_instructions`,** which checks a key at runtime and accepts only versioned names such as `reflection_v1`. The tests' prompt lives in `tests/privacy/prompts/`.
- **AC-12b watches `lumen.privacy.openai`,** the name PR 2's client will have. Until then it passes with nothing to find. It resolves relative imports against each file's package, so `from .openai import X`, `from . import openai` and `from ..privacy.openai import X` count too; a temporary module with each of five import forms made it fail (review of 0028659).
- **The audit API also returns each row's `id`,** for the page's list, and refuses a cursor it didn't issue with `422 invalid_cursor`.
- **The Privacy page says no feature uses a hosted model yet,** which the first feature changes. Turning local-only off asks in the page itself, not with a browser dialog.
- **`clean_db` and `as_role` moved to `tests/conftest.py`,** shared by the API and gateway tests.

**Mutation check and fault injection**
- **`make mutate GROUPS=hosted`: 22 of 22 caught,** covering every item of §4 that can be a single change. A 23rd mutant was added afterwards (below); it was checked by hand with the same edit.
- **"A row written for `storage_failed`" isn't a mutant,** because the code can't do it: the `hosted_outcome` database enum has no such value, so the database refuses the row whatever the code tries. AC-8 asserts that no row exists.
- **"A failed write of a blocked row raised as `storage_failed`"** became the realistic version of that bug: the write's failure isn't suppressed, so the database's error escapes instead of the original reason. AC-8c catches it.
- **Fault injection found a gap:** holding a transaction open during the hosted call passed every test, although §2.1 forbids it, because a slow call would hold a pooled connection for up to a minute. AC-1's test now counts `lumen_app` connections inside a transaction on the test database while the fake model answers, and that fault is the 23rd mutant.
- **One-off faults that showed nothing wrong:** 40 calls for one person from 8 threads gave 40 `sent` rows and the same reply; 30 failed calls in a row left no connection checked out of the pool. The gateway keeps no state between calls, so these aren't kept as tests.

### PR 2: the provider

**Decided with the owner during implementation (2026-12-05)**
- **Q13, invented and variant placeholders:** a placeholder whose type and number were never issued is *invented*, in any form (`[PERSON_9]` or `Person 9`): it stands for nothing. A *variant* is only another form of an issued placeholder. `GLOSSARY.md` defines both, with *exact* and *dropped*.
- **Q14, dropped placeholders** are reported, with no bar and no rule: the prompt lets a reply leave one out.
- **Q15, a reply cut off at the token cap is a `bad_reply`,** as is a refusal with no text. The person gets nothing rather than half a sentence.
- **Q16, only measured models:** the gateway's `MEASURED_MODELS` lists the models whose placeholder replies were measured, and `hosted_model` returns no client for any other, so a `HOSTED_MODEL` in `.env` that wasn't measured can't be used. The test in §2.5 covers the default in the code; this covers `.env`.
- **Q17, the measurement's way in:** only `scripts/eval_rehydration.py` passes `for_measurement=True`, to measure a model before it's listed. A test checks that `MEASURED_MODELS`, the default `HOSTED_MODEL` and `evals/rehydration/measured_model.json` agree, and that the measurement prompt hasn't changed since.
- **Q18, an unmeasured model is `not_configured`,** like a missing key: no usable hosted model is set up. No migration.
- **Q19, the run file stays local** (`evals/rehydration/runs/`, gitignored), as the redaction runs do. This spec holds the counts and every non-exact form, word for word.
- **Q20, a $1 hard cap on the run,** enforced in the script (below). The owner has $20 on the account.
- **Q21, `GLOSSARY.md`** is added at the root, for the privacy vocabulary specs 011 and 012 share.

**Decided in the code**
- **Chat Completions with `"store": false`,** not the Responses API, so OpenAI keeps no application state (§2.2's terms). Each call sets `max_completion_tokens` to 1,024, reasoning included, which caps what one call can cost.
- **The types the gateway and the client share** (`HostedReply`, `HostedModel`, `MalformedReplyError`, the token cap) live in `lumen.privacy.provider`, so neither imports the other the wrong way round. The gateway builds the client through `hosted_model`, so `lumen.privacy.hosted` stays its only importer, and AC-12b now has something to watch.
- **A reply that breaks OpenAI's documented shape raises `MalformedReplyError`, which the gateway records as `bad_reply`;** any other failure is `provider_failed`. The shape: a first choice with string content and `finish_reason` `"stop"`, and non-negative integer token counts (a `true` isn't a count).
- **The client's errors carry no message and no cause or context,** as the gateway's do: they're raised outside the `except` block, because a provider's error can echo the request, key included.
- **TLS is verified against the system's certificates,** through `httpx2`'s `truststore`. The tests use `trustme`, a new dev dependency, for a test CA and a local HTTPS server.
- **The Privacy page names OpenAI** and says, before a person can allow hosted calls, that what is sent may be kept for up to 30 days and reviewed if flagged, and isn't used for training.
- **The measurement prompt is `src/lumen/privacy/prompts/rehydration_v1.txt`.** Its four examples are invented and use placeholders only; three were rewritten because their sentence frames came close to dev entries (en-dev-10, pt-dev-02) or used a phrase from a held-out entry (mixed-test-16). It isn't a shipped prompt: features bring their own.
- **The run's spending guard:** it refuses to start unless the worst case (every reply using its whole cap, at ten times gpt-6-luna's listed price of $0.10 and $0.50 per million tokens in and out) is under $1, and stops if what it has spent reaches $1. The listed price comes from third-party listings; OpenAI's own pricing page showed no figure when checked.
- **The run uses the test database as `lumen_app`, under RLS,** with a test user created and deleted by the owner role, and stops after the first call if the provider fails, since the rest would too.

**Mutation check and fault injection**
- **`make mutate GROUPS=hosted`: 31 of 31 caught,** with 8 new mutants: a malformed reply recorded as a provider failure, redirects followed, proxy settings used, `http://` allowed, certificates not verified, the exchange stored by OpenAI, the provider's error text in the exception, and a reply cut off at the cap accepted.
- **Two more mutants, added after the measurement and checked one by one against the privacy tests:** a model that wasn't measured used, and re-hydration guessing at variants. Both are caught.
- **The review of fa26b56 found two gaps, now closed:**
  - **TLS verification on the production path wasn't tested.** Every test passed its own CA, so changing only the default to "don't verify" passed every test. A test now builds the client as production does, with no CA passed in, and checks that the test server's certificate is refused before any request arrives. "Certificates not verified by default" is the 34th mutant.
  - **The proxy test could pass without proving anything** when `NO_PROXY` exempts the test server. With `NO_PROXY=127.0.0.1` and the client using proxy settings, the old test passed; the test now clears `NO_PROXY`, and it fails.

**The re-hydration measurement (AC-16)**

Run `20261205T181725Z-dev-gpt-6-luna.jsonl`, on 2026-12-05: the 120 dev entries of the redaction set, redacted by `gemma4:26b` with redaction_v4 and sent through the gateway's real path to `gpt-6-luna` with `rehydration_v1` (sha256 `162e6866…`).

| | en | pt | mixed | all |
|---|---|---|---|---|
| placeholders issued | 103 | 108 | 103 | **314** |
| exact placeholders written (occurrences) | 68 | 72 | 74 | **214** |
| variants | 0 | 0 | 0 | **0** |
| invented placeholders | 0 | 0 | 0 | **0** |
| dropped placeholders | 35 | 37 | 31 | **103** |
| other bracketed text | 0 | 0 | 0 | **0** |

- **Every call succeeded:** 120 replies, 120 `sent` events and 120 `sent` audit rows; no reply was cut off (the longest used 461 of 1,024 tokens). 96,004 tokens in and 17,519 out: about $0.02 at the listed price.
- **Checked by hand beyond the counter:** with the exact placeholders taken out, no reply holds a bracket, a `_` before a number, or a type word in English or Portuguese followed by a number (such as `Pessoa 1` or `place 2`). So no translated or spelled-out form slipped past the counter.
- **Dropped placeholders are expected,** since the prompt lets a reply leave one out (Q14). 8 replies mention none of theirs, which the rule doesn't need to handle: nothing is left to put back.
- **The rule (Q11): exact matching stays.** No variant appeared, so re-hydration maps back only placeholders written exactly as issued, and leaves anything else as written. Spec 011's re-hydration test now also pins that `Person 1`, `[person_1]` and `PERSON_1` stay as written, and a mutant that maps variants back is caught.
- **The record** is `evals/rehydration/measured_model.json`: the model, the prompt and its hash, and the run. `gpt-6-luna` is the only entry in `MEASURED_MODELS`.

## 8. Open questions

None: the owner decided Q1–Q12 (§6).
