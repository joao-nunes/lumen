# Spec 013: Safety plan and crisis resources

**Status:** Draft. The owner decided Q1–Q9 (§6) before it was written; Q10–Q13 (§8) are open.
**Builds on:** spec 001 (auth and the HTTP API), spec 005 (logging), spec 010 (personal context, the same kind of Tier 0 storage). This is the first of Milestone 4's three specs (Q1).

## 1. Goal

`PROJECT.MD` §4.5 and §12 route a concerning message to a safety workflow that shows the person **their own safety plan alongside crisis resources**, not generic text. Before any gate can trigger it (spec 014), the plan and the resources have to exist. This spec builds them:

- **The safety plan:** the person writes their own plan, in the six sections of the Stanley-Brown Safety Planning Intervention, ideally with their therapist.
- **Crisis resources:** a fixed, checked list of Portuguese crisis lines, shown with the plan and reachable from every signed-in page in one click.

> A person opens "Safety plan" and writes, under *People to contact for help*, "My sister Rita, 912 345 678". Weeks later, on a bad night, they click "Need help now?" in the header. The page shows 112, the 1411 suicide-prevention line, SNS 24's psychological counselling line and SOS Voz Amiga, each a tap-to-call link, and then their own plan, with Rita's number as a link too. Nothing they wrote has left the computer.

No model reads the plan in this spec, and none ever sends it anywhere: it is Tier 0.

### Non-goals
- **The input safety gate, the safety workflow and the safety evaluation set** (spec 014). Here, the person opens the plan themselves.
- **Orchestration and the output safety check** (spec 015).
- **Version history** of the plan (Q5). There is one current plan.
- **Application-level encryption** (Q7). The plan is protected like all user data, by row-level security; encryption for all user data is Milestone 9.
- **Typed contacts** (Q8). Every section holds short free-text items.
- **PDF export** (Q9). The page prints.
- **Crisis resources outside Portugal.**
- **Using the plan's names for redaction.** See Q12.

## 2. Decisions

### 2.1 The plan

- **Six sections, from the Stanley-Brown structure** (`PROJECT.MD` §4.5), in this order:
  1. `warning_signs`: personal warning signs that a crisis may be coming.
  2. `coping_strategies`: things I can do on my own to take my mind off my problems.
  3. `distractions`: people and places that help me feel better or take my mind off things.
  4. `people_to_ask`: people I can ask for help.
  5. `professionals`: professionals or services I can contact, such as my therapist.
  6. `safe_environment`: ways to make my surroundings safer.

  The keys are Lumen's own. The titles and the one-line help under each are drafts for the professional review (§2.6).
- **Each section is a list of short free-text items** (Q8), in the order the person puts them. Limits on the number and length of items are Q10.
- **One current plan per person** (Q5). Saving replaces the whole plan; the person can delete it completely.
- **The plan is Tier 0.** It names the people in a person's life and their worst moments. It is shown only to its owner, never to a model, and never logged.

### 2.2 Crisis resources

- **A fixed list, in the code, versioned like a prompt** (Q4). It never depends on what a person typed, and always shows, with or without a plan.
- **It lives in the web app, with no API call,** so "Need help now?" still shows the numbers when the API or the database is down. The list's check date is in the same file.
- **The list, as checked on 2026-12-05,** most urgent first:

  | Service | Number | Hours | Source |
  |---|---|---|---|
  | **112**, emergency | 112 | Always | European emergency number; listed with INEM in the Ordem dos Psicólogos' suicide factsheet. *For the review: wording "if you are in immediate danger".* |
  | **Linha Nacional de Prevenção do Suicídio** | 1411 | "24h por dia, todos os dias do ano"; free ("A linha é gratuita? Sim.") | [SNS 24](https://www.sns24.gov.pt/pt/servico/linha-nacional-de-prevencao-do-suicidio/). Answered by clinical psychologists and nurses specialised in mental health; for suicidal thoughts and self-harm. High-risk calls go to INEM's CODU. Minors need a parent's consent. |
  | **SNS 24, psychological counselling** | 808 24 24 24, option 4 | 24 hours, every day | 808 24 24 24 is on [the SNS 24 home page](https://www.sns24.gov.pt/). Option 4 and its hours come from [a gov.pt news item](https://www.gov.pt/noticias/linha-de-aconselhamento-psicologico-do-sns-24-disponivel-em-ingles), not an SNS 24 page. *For the review: confirm option 4.* The 1411 page says this line isn't exclusive to suicide risk and that 1411 is the right line for it. |
  | **SOS Voz Amiga** | 213 544 545, 912 802 669, 963 524 660, 930 712 500 | Every day, 15:30–00:30 | [sosvozamiga.org](https://www.sosvozamiga.org/contactos). Anonymous emotional support. The site doesn't say whether calls are free. |

- **Every number is a tap-to-call link** (`tel:+351…`, or `tel:112` and `tel:1411`).
- **The list goes stale on purpose.** A test fails when its check date is older than the limit in Q11, so someone checks every number again, as `osv-scanner.toml` exceptions expire.
- **Not listed:** lines for a narrower audience (students, children) or with numbers that differ between sources, such as Conversa Amiga's. A line is added only with an official page behind it.

### 2.3 Storage

- **A new table `safety_plans`:** `user_id` (primary key, `ON DELETE CASCADE`), `sections` (JSONB: each section key to its list of items), `updated_at`. One row per person, created by the first save.
- **Forced RLS** with a `user_isolation` policy (`USING` and `WITH CHECK`), and grants to `lumen_app` of `SELECT`, `INSERT`, `UPDATE` and `DELETE`, as CLAUDE.md requires. Deleting the plan is the person's right, unlike the audit log.
- **The API validates the shape,** and the database stores what it accepted: exactly the six keys, each a list of non-empty strings within Q10's limits.

### 2.4 API

- `GET /api/safety-plan`: `{"sections": {"warning_signs": [...], ...}, "updated_at": "…"}`, with all six keys always present. A person with no plan gets six empty lists and `updated_at: null`.
- `PUT /api/safety-plan` with `{"sections": {...}}` replaces the plan. Every key must be present; an unknown key, an empty item or an item over the limits is `422`, and nothing is saved.
- `DELETE /api/safety-plan` removes it; `GET` then returns the empty plan. Deleting when there's no plan is a `204` too.
- Times are UTC, in ISO 8601, as everywhere else.

### 2.5 The web app

- **"Safety plan" in the header** (Q6), next to Personal context and Privacy, opens `/safety-plan`: the person's plan, an "Edit" mode, and the crisis resources.
- **"Need help now?" on every signed-in page** (Q6), visually distinct in the header, opens `/help`: the crisis resources first, then the person's own plan. If the plan can't be loaded, the resources still show, with a line saying the plan couldn't be loaded.
- **Phone numbers in items become tap-to-call links** (Q8): a Portuguese number of 9 digits starting with 2 or 9, with or without `+351` or spaces, and 112 and 1411. Everything else stays plain text, rendered by React as text, never as HTML.
- **An empty plan** shows the resources and an invitation to write the plan, suggesting doing it with a therapist.
- **Printing** (Q9): a print stylesheet hides the header and buttons and prints the plan and the resources.
- **Nothing is shown when signed out** (Q6).
- The page's own text is in English, like the rest of the app; the services keep their Portuguese names (Q13).

### 2.6 Professional review (Q2)

Before the implementation PR merges, the owner shows a professional, such as their therapist: the section titles and their help text, the crisis list and its wording, the "Need help now?" page and the empty-plan invitation. §7 records that the review happened, who reviewed in role terms only, what changed, and the date. Anything they flag that changes scope comes back as a spec change.

### 2.7 Delivery

One implementation PR after this spec is approved: the table, the API, both pages and the crisis list, with tests first, fault injection and mutants, and §7 filled in.

## 3. Acceptance criteria

- **AC-1 (a new person):** `GET /api/safety-plan` returns six empty lists and `updated_at: null`. `/safety-plan` shows the four crisis resources and the invitation.
- **AC-2 (save and read back):** `PUT` with `people_to_ask: ["My sister Rita, 912 345 678"]` and the other five empty, then `GET`, returns exactly that, with `updated_at` from the injected clock. A second `PUT` replaces it entirely.
- **AC-3 (validation):** each of: a missing key, an unknown key, an empty or whitespace-only item, an item over the length limit, a section over the item limit, a non-string item: `422` with a documented error code, and the saved plan is unchanged.
- **AC-4 (isolation):** as `lumen_app`, one person can't read, insert, update or delete another's plan (RLS, as spec 012's AC-10).
- **AC-5 (delete):** `DELETE` then `GET` returns the empty plan; the row is gone. `DELETE` with no plan is `204`.
- **AC-6 (account deletion):** deleting the account deletes the plan.
- **AC-7 (help from anywhere):** every signed-in page has "Need help now?". `/help` shows the four resources as `tel:` links with the numbers in §2.2, then the person's plan. With the API failing, the resources still show.
- **AC-8 (numbers as links, text as text):** in items, `912 345 678`, `+351 213 544 545`, `112` and `1411` become `tel:` links; `<b>Rita</b>` shows as those characters, not bold; `Room 1412` and `2025` stay plain text.
- **AC-9 (the list goes stale):** with the clock past the check date plus Q11's limit, the crisis-list test fails.
- **AC-10 (never logged):** a `PUT` with a marker string in an item leaves no trace of it in any log line.

**Untested by justification:** the print stylesheet (CSS only; checked by printing the page once, recorded in §7); the wording itself, which the professional review covers.

## 4. Mutation check

A `safety` group in `make mutate`, because this is what a person sees in a crisis:
- the `user_isolation` policy's `WITH CHECK` relaxed to `true`
- the `DELETE` grant removed
- a validation limit removed, or an empty item accepted
- a crisis number changed by one digit
- the resources hidden when the plan fails to load
- an item rendered as HTML
- the phone pattern widened to any number, or narrowed to miss `+351`

## 5. Delivery

1. This spec, with the owner's answers to §8.
2. The implementation PR of §2.7, with the professional review of §2.6 recorded before it merges.
3. `PROJECT.MD` §4.5 and §14 updated: the crisis resources, and Milestone 4's three specs in order.

## 6. Decisions

| # | Question | Decision |
|---|---|---|
| Q1 | Which part of Milestone 4 comes first? | **Safety first,** as three specs: 013 the safety plan, 014 the input gate and safety workflow, 015 orchestration with the output check. No conversational feature exists without the gate. (owner, 2026-12-05) |
| Q2 | Does a professional review the safety content? | **Yes.** Each safety spec has a step where the owner shows its wording, categories and responses to a professional before it ships, recorded in the spec (§2.6). (owner, 2026-12-05) |
| Q3 | Does the LangGraph decision wait? | **Yes, until spec 015,** with the trade-offs written out. Specs 013 and 014 stay framework-free. (owner, 2026-12-05) |
| Q4 | Which crisis resources, and who maintains them? | **A fixed, checked list in the code, always shown,** plus the person's own contacts in their plan. (owner, 2026-12-05) |
| Q5 | One plan, or versions? | **One current plan,** edited in place and deletable. History can come later if therapy shows a need. (owner, 2026-12-05) |
| Q6 | Where can the person reach it? | **A "Safety plan" header link, and "Need help now?" on every signed-in page,** opening the resources and the plan. Nothing when signed out. (owner, 2026-12-05) |
| Q7 | Extra encryption at rest? | **Out of scope,** as for check-ins and personal context; Milestone 9 owns it for all user data. (owner, 2026-12-05) |
| Q8 | How structured is each section? | **A list of short free-text items,** with phone numbers shown as tap-to-call links. (owner, 2026-12-05) |
| Q9 | Should the plan print? | **Yes, with a print stylesheet.** No PDF export. (owner, 2026-12-05) |

## 7. Added during implementation (for review)

Nothing yet.

## 8. Open questions

- **Q10: Limits on the plan.** *Recommended: at most 20 items per section and 300 characters per item.* Enough for a full plan; a bound stops a runaway paste or a malicious client from storing megabytes in one row.
- **Q11: When does the crisis list go stale?** *Recommended: 6 months after its check date.* Services change numbers and hours rarely, but a wrong number in a crisis is the worst failure this page can have. Scanner exceptions expire within three months; a looser bound fits here, because a change of number is usually announced well ahead.
- **Q12: Should names in the plan be replaced in redaction too,** like names from the personal context (spec 010)? The plan names exactly the people a person turns to. *Recommended: not in this spec.* Nothing hosted reads text near the plan yet. Decide it in spec 014, where the gate and the plan first meet, so the plan doesn't start feeding a model in a spec about writing it.
- **Q13: The page's language.** The app is in English (`lang="en"`). *Recommended: English text, with each service's Portuguese name.* Translating the app is its own decision; the reviewer can say whether the help page needs Portuguese sooner. This narrows what was said before Q1, that safety content would be in Portuguese and English: that applies to the classifier's input in spec 014.
