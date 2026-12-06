# Spec 013: Safety plan and crisis resources

**Status:** Approved, 2026-12-06 (PR #94; decisions in §6, implementation additions in §7). The professional review of §2.6 is still to come, before the implementation merges.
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
- **Application-level encryption** (Q7). The plan is protected like all user data, by row-level security. `PROJECT.MD` §6.2 says the safety plan should be encrypted at the application level, but how is an open design question (§18, "Application-level encryption and key management") that no milestone owns yet; this spec doesn't settle it.
- **Typed contacts** (Q8). Every section holds short free-text items.
- **PDF export** (Q9). The page prints.
- **Crisis resources outside Portugal.**
- **Questionnaire items about self-harm.** `PROJECT.MD` §12 routes a positive answer into the safety workflow; that's spec 014, with the workflow.
- **Editing in two tabs at once.** Saving replaces the whole plan, so the last save wins.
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
- **Each section is a list of short free-text items** (Q8), in the order the person puts them: at most 20 items per section and 300 characters per item (Q10).
- **One current plan per person** (Q5). Saving replaces the whole plan; the person can delete it completely.
- **The plan is Tier 0.** It names the people in a person's life and their worst moments. It is shown only to its owner, never to a model, and never logged.

### 2.2 Crisis resources

- **A fixed list, in the code** (Q4). It never depends on what a person typed, and always shows, with or without a plan. One file holds the list and its check date. The tests write every number out literally rather than importing the list, so changing a number fails a test until someone checks it and changes the test too.
- **It lives in the web app, with no API call,** so the numbers don't depend on the plan's request succeeding. When the API or the database is down, the signed-in pages don't render at all, so the "couldn't be reached" screen shows the four services too (Q14).
- **The list, as checked on 2026-12-05,** most urgent first. Every claim is quoted from the page linked beside it:

  | Service | Number | Hours | Source |
  |---|---|---|---|
  | **112**, emergency | 112 | Always *(not quoted: for the review)* | [SNS 24, Aconselhamento psicológico](https://www.sns24.gov.pt/servico/aconselhamento-psicologico-no-sns-24/): "deve ligar imediatamente para o 112, o número de emergência médica, operado pelo INEM". *For the review: the wording "if you are in immediate danger".* |
  | **Linha Nacional de Prevenção do Suicídio** | 1411 | "24h por dia, todos os dias do ano" | [SNS 24, Linha nacional de prevenção do suicídio](https://www.sns24.gov.pt/pt/servico/linha-nacional-de-prevencao-do-suicidio/). Free ("A linha é gratuita? Sim."). Answered by clinical psychologists and nurses specialised in mental health; for suicidal thoughts and self-harm. High-risk calls go to INEM's CODU. Minors may call ("Sim"), with a parent's consent. *For the review: whether to show this, so it doesn't discourage a minor from calling.* |
  | **SNS 24, psychological counselling** | 808 24 24 24, then option 4 | "24 horas por dia, 7 dias por semana" | [SNS 24, Aconselhamento psicológico](https://www.sns24.gov.pt/servico/aconselhamento-psicologico-no-sns-24/): "ligar … 808242424. Depois deve selecionar a opção 4"; also [gov.pt, 2023-09-04](https://portugal.gov.pt/pt/gc23/comunicacao/noticias/linha-de-apoio-psicologico-do-sns-24-ja-atendeu-mais-de-240-mil-chamadas). The page says the line "não é destinada ao atendimento direto de situações de risco de suicídio", and the 1411 page names 1411 as the right line for that. *For the review: whether to show it, given that.* |
  | **SOS Voz Amiga** | 213 544 545, 912 802 669, 963 524 660, 930 712 500 | "Diariamente das 15h30 às 00h30" | [sosvozamiga.org, Contactos](https://www.sosvozamiga.org/contactos). Emotional support "sem constrangimentos e em anonimato" ([home page](https://www.sosvozamiga.org/)). The site labels the numbers "Chamada para rede fixa nacional" and "Chamada para rede móvel nacional": charged as a normal national call. *For the review: the cost wording.* |

  Hours are shown as text: the pages' hours translated into English (Q13), never converted to another timezone. The app shows "Always" for 112, "24 hours a day, every day of the year" for 1411, "24 hours a day, 7 days a week" for SNS 24 and "Daily, 15:30 to 00:30" for SOS Voz Amiga; the reviewer may change the wording (§2.6). No page states a timezone; the page shows the hours without one. *For the review: whether to label them "mainland Portugal time", since the Azores are an hour behind.* Neither SNS 24 page shows a date, so their being current rests on the check date and the staleness test below.
- **Every number is a tap-to-call link** (`tel:+351…`, or `tel:112` and `tel:1411`).
- **The list goes stale on purpose.** A pure function takes the check date and today's date (Lisbon) and says whether the list is stale: fresh up to the same calendar day 6 months later, or the last day of that month when it has no such day, and stale from the next day (Q11). A live test calls it with the real date and fails when it's stale, so someone checks every number again, as `osv-scanner.toml` exceptions expire. It also runs in the daily scheduled CI job, next to `make audit`, so a stale list is caught even when nothing is merged.
- **Not listed:** lines for a narrower audience (students, children) or with numbers that differ between sources, such as Conversa Amiga's. A line is added only with an official page behind it.

### 2.3 Storage

- **A new table `safety_plans`:** `user_id` (primary key, `ON DELETE CASCADE`), `sections` (JSONB: each section key to its list of items), `updated_at`. One row per person, created by the first save.
- **Forced RLS** with a `user_isolation` policy (`USING` and `WITH CHECK`), and grants to `lumen_app` of `SELECT`, `INSERT`, `UPDATE` and `DELETE`, as CLAUDE.md requires. Deleting the plan is the person's right, unlike the audit log.
- **The API validates the shape,** and a database `CHECK` backs it, as spec 010's did: exactly the six keys, each a list. The item limits are checked in the API, counting characters as Unicode code points; the web app counts the same way.

### 2.4 API

- `GET /api/safety-plan`: `{"sections": {"warning_signs": [...], ...}, "updated_at": "…"}`, with all six keys always present. A person with no plan gets six empty lists and `updated_at: null`.
- `PUT /api/safety-plan` with `{"sections": {...}}` replaces the plan and returns `200` with the same body as `GET`. Every key must be present; an unknown key, an empty item or an item over the limits is `422 invalid_request`, the API's existing validation error, and nothing is saved. Items are trimmed of leading and trailing spaces before validation and storage (Q15). Saving six empty lists deletes the plan, as `DELETE` does (Q16).
- `DELETE /api/safety-plan` removes it; `GET` then returns the empty plan. Deleting when there's no plan is a `204` too.
- Times are UTC, in ISO 8601, as everywhere else.

### 2.5 The web app

- **"Safety plan" in the header** (Q6), next to Personal context and Privacy, opens `/safety-plan`: the person's plan, an "Edit" mode, and the crisis resources.
- **"Need help now?" on every signed-in page** (Q6), placed in `AuthenticatedLayout` so a new route can't miss it, visually distinct in the header, opens `/help`: the crisis resources first, then the person's own plan. If the plan can't be loaded, the resources still show, with a line saying the plan couldn't be loaded. When the whole app can't reach the API, the "couldn't be reached" screen shows the four services (Q14); the plan stays behind sign-in. So does the loading screen while the session check is pending, because a request that hangs, rather than fails, would otherwise leave no numbers on screen for as long as it hangs.
- **Each crisis service shows its name, every number as visible text, its hours and any menu step** ("then press 4"), with each number also a `tel:` link. On a desktop a `tel:` link may do nothing, and a person calling at 01:00 needs to know SOS Voz Amiga is closed.
- **In Edit mode, each item shows its length as `N / 300`,** counted in code points as the API counts them, and accepts no text past 300; the browser's `maxLength` isn't used, because it counts UTF-16 units. A section's "Add item" button is disabled at 20 items. Saving drops items left empty or holding only whitespace, so a blank "Add item" never makes the API reject the whole plan; if every item is blank, the save sends six empty lists and the plan is deleted (Q16). So the web app never sends a plan the API would reject for its limits or for an empty item. If a save fails anyway, for any reason other than an ended session (a network error, a `5xx`, a `403` or a `422`), Edit mode keeps what the person wrote and shows Lumen's own message, "The plan wasn't saved. Your changes are still here; try again.", never the API's message, which for a `403` says to reload the page and would lose the edits. On a `403`, the screen calls `GET /auth/me`, which reissues the CSRF cookie, so trying again can succeed without a reload. If it fails because the session has ended (`401`), the app goes to sign-in as on every other page and the unsaved edits are lost: keeping Tier 0 text in the browser past the session would show it to the next person who signs in there (Q6).
- **Every item input has spellcheck off,** as the personal-context box does (spec 010 §7): some browsers' enhanced spellcheck sends typed text to an online service, and the plan is Tier 0.
- **Phone numbers in items become tap-to-call links** (Q8): a Portuguese number of 9 digits starting with 2, 8 or 9 (so `808 24 24 24` and 800 numbers count), with or without `+351` or `00351`, with at most one space, dot or hyphen between any two digits, in groups of at least 2 digits (so `22 203 07 07` counts); and 112 and 1411, written without separators. A number, with its prefix if it has one, is matched only when no digit sits directly before or after it, nor is separated from it by a single space, dot or hyphen, on either side. So `9123456789`, `1121`, `912 345 678 9`, `Call 112 345 678 now` and `Next session 2026-12-05 9:00` stay plain text rather than dialling part of them, and `+34 912 345 678` isn't dialled as a Portuguese number. The price is that a number followed by one separator and a digit, as in `912 345 678 2 more tries`, stays plain too: a missed link, never a wrong one. Everything else stays plain text, rendered by React as text, never as HTML.
- **An empty plan** shows the resources and an invitation to write the plan, suggesting doing it with a therapist.
- **Printing** (Q9): a print stylesheet hides the header and buttons and prints the plan and the resources.
- **Nothing is shown when signed out** (Q6).
- The pages' own text is in English, like the rest of the app; the services keep their Portuguese names, and their quoted hours are translated (Q13).

### 2.6 Professional review (Q2)

Before the implementation PR merges, the owner shows a professional, such as their therapist: the section titles and their help text, the crisis list and its wording, the "Need help now?" page and the empty-plan invitation. §7 records that the review happened, who reviewed in role terms only, what changed, and the date. Anything they flag that changes scope comes back as a spec change.

### 2.7 Delivery

One implementation PR after this spec is approved: the table, the API, both pages and the crisis list, with tests first, fault injection and mutants, and §7 filled in.

## 3. Acceptance criteria

- **AC-1 (a new person):** `GET /api/safety-plan` returns six empty lists and `updated_at: null`. `/safety-plan` shows the four crisis resources and the invitation.
- **AC-2 (save and read back):** `PUT` with `people_to_ask: ["My sister Rita, 912 345 678"]` and the other five empty, then `GET`, returns exactly that, with `updated_at` from the injected clock. A second `PUT` replaces it entirely. `"  Rita  "` is stored and returned as `"Rita"` (Q15). A `PUT` with six empty lists, then `GET`, returns six empty lists and `updated_at: null`, and the row is gone (Q16).
- **AC-3 (validation):** each of: a missing key, an unknown key, an empty or whitespace-only item, an item of 301 characters, a section of 21 items, a non-string item: `422 invalid_request`, and the saved plan is unchanged, not partly saved. At the limits, a section of exactly 20 items, one of them exactly 300 code points ending in `😀` (one code point, two UTF-16 units), is accepted by the API and by the web app, which shows `300 / 300`. In the web app, typing one more character into that item leaves it at 300 code points, and the section's "Add item" button is disabled at 20 items. Saving with one item blank and one of only spaces sends neither, and the rest of the plan is saved. When the `PUT` fails with a network error, a `5xx` or a `403`, Edit mode still holds every item as typed and shows "The plan wasn't saved. Your changes are still here; try again.", with no text telling the person to reload. After a `403` with a stale CSRF cookie, pressing Save again saves the plan. When it fails with `401`, the app shows sign-in, and signing in again shows the saved plan, not the unsaved edits.
- **AC-4 (isolation):** `test_every_user_owned_table_is_protected_and_runtime_roles_cannot_bypass_it` covers the new table; as `lumen_app`, one person can't read, insert, update or delete another's plan (RLS, as spec 012's AC-10).
- **AC-5 (delete):** `DELETE` then `GET` returns the empty plan; the row is gone. `DELETE` with no plan is `204`.
- **AC-6 (with the account):** deleting the `users` row removes the plan (`ON DELETE CASCADE`). Deleting an account is Milestone 9's work (spec 001's non-goals), as in spec 012 §2.4.
- **AC-7 (help from anywhere):** every signed-in page has "Need help now?", and no signed-out page does. `/help` shows the four services, each with its name, every number from §2.2 written out in the test as visible text and as a `tel:` link, its hours as the English text in §2.2, and "then press 4" for SNS 24; then the person's plan. When the plan's request fails, the services still show with the "couldn't be loaded" line. With `/auth/me` failing, the "couldn't be reached" screen shows the four services, and nothing of the person's plan (Q14). With `/auth/me` still pending, the loading screen shows the four services too; with the plan's request still pending, `/help` shows them above a loading line.
- **AC-8 (numbers as links, text as text):** in items, `912 345 678`, `912-345-678`, `+351 213 544 545`, `00351 912 345 678`, `912.345.678`, `912345678`, `808 24 24 24`, `22 203 07 07`, `112` and `1411` become `tel:` links, each dialling the number with every separator removed and the prefix normalised to `+351`: `912-345-678`, `912.345.678`, `912345678` and `00351 912 345 678` all dial `tel:+351912345678`, `808 24 24 24` dials `tel:+351808242424`, `22 203 07 07` dials `tel:+351222030707`, and `112` and `1411` dial `tel:112` and `tel:1411`; `<b>Rita</b>` shows as those characters, not bold; `Room 1412`, `2025`, `9123456789`, `1121`, `912 345 678 9`, `Call 112 345 678 now`, `Next session 2026-12-05 9:00`, `+34 912 345 678` and `912 345 678 2 more tries` stay plain text, with no part of them linked. Every item input has spellcheck off.
- **AC-9 (the list goes stale):** with dates injected, a list checked on 2026-12-05 is fresh on 2027-06-05 and stale on 2027-06-06; one checked on 2027-08-31 is fresh on 2028-02-29 and stale on 2028-03-01; one checked on 2027-03-31 is fresh on 2027-09-30 and stale on 2027-10-01, which a fixed 182 days would get wrong. The live test calls the same function with the real date, in CI and in the daily job.
- **AC-10 (stays where it's put):** a `PUT` with a marker string in an item, including a rejected one, leaves no trace of it in any log line, any error message, or any table other than `safety_plans`, as spec 010's AC-4.

**Untested by justification:** the print stylesheet (CSS only; checked by printing the page once, recorded in §7); the wording itself, which the professional review covers.

## 4. Mutation check

A `safety` group in `make mutate`, because this is what a person sees in a crisis. Most of these mutants are in the web app, so the implementation teaches `scripts/mutate.py` to run the web tests (`pnpm test`) for a mutant in `web/`, not only pytest:
- the `user_isolation` policy's `WITH CHECK` relaxed to `true`
- the `DELETE` grant removed
- a validation limit removed, or an empty item accepted
- a limit off by one, or characters counted in UTF-16 units in the web app
- a blank item sent to the API, the person's edits discarded on any failure other than a `401`, or kept after a `401`
- a failed save showing the API's message, or a retry after a `403` that doesn't refresh the CSRF cookie
- a crisis number changed by one digit
- the resources hidden when the plan fails to load
- an item rendered as HTML
- the phone pattern widened to any number, narrowed to miss `+351`, matching inside a longer run of digits, or accepting a group of one digit
- `ON DELETE CASCADE` dropped
- a rejected `PUT` that saves part of the plan
- "Need help now?" missing from a page, or shown when signed out
- the services missing from the "couldn't be reached" screen
- the staleness check disabled, or stale one day early or one day late
- items stored untrimmed
- a number in an item linked to the wrong `tel:` target, such as keeping `00351` or the dots
- six empty lists saved as a row instead of deleting the plan
- the services missing from the loading screen, or from `/help` while the plan loads
- spellcheck left on in an item input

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
| Q7 | Extra encryption at rest? | **Out of scope.** Application-level encryption is an open design question in `PROJECT.MD` §18, wider than this plan; §6.2's intent for the safety plan stands for when it's decided. (owner, 2026-12-05) |
| Q8 | How structured is each section? | **A list of short free-text items,** with phone numbers shown as tap-to-call links. (owner, 2026-12-05) |
| Q9 | Should the plan print? | **Yes, with a print stylesheet.** No PDF export. (owner, 2026-12-05) |
| Q10 | Limits on the plan? | **At most 20 items per section and 300 characters per item.** Enough for a full plan; a bound stops a runaway paste or a malicious client from storing megabytes in one row. (owner, 2026-12-05) |
| Q11 | When does the crisis list go stale? | **6 months after its check date.** A wrong number is the worst failure this page can have; changes of number are usually announced well ahead. (owner, 2026-12-05) |
| Q12 | Are names in the plan replaced in redaction, like the personal context's? | **Not in this spec.** Nothing hosted reads text near the plan yet; spec 014 decides it, where the gate and the plan first meet. (owner, 2026-12-05) |
| Q13 | The pages' language? | **English, like the rest of the app, with each service's Portuguese name.** Translating the app is its own decision; the reviewer can say whether the help page needs Portuguese sooner. (owner, 2026-12-05) |
| Q14 | What shows when the app can't reach the API at all? | **The four crisis services, on the "couldn't be reached" screen.** They're public numbers built into the web app, with nothing of the person's in them, so this keeps Q6: the plan stays behind sign-in. (owner, 2026-12-05) |
| Q15 | Are items trimmed? | **Yes,** before validation and storage, as spec 010 does. (owner, 2026-12-05) |
| Q16 | What does saving six empty lists do? | **It deletes the plan,** as `DELETE` does and as spec 010 does for empty text. (owner, 2026-12-05) |

## 7. Added during implementation (for review)

### Professional review (§2.6)

**Not yet done.** Before the implementation PR merges, the owner records here: the date, the reviewer's role (no name), what they reviewed and what changed. The wording to review: the section titles and help in `web/src/safety/sections.ts`, the services' descriptions in `web/src/safety/crisisResources.ts`, the empty-plan invitation in `web/src/safety/PlanView.tsx`, and the pages' introductions in `web/src/screens/SafetyPlanScreen.tsx` and `HelpScreen.tsx`. The "For the review" notes in §2.2 travel with it.

### Print check (§3)

Checked 2026-12-06 in Chromium (Playwright, print media, A4): `/safety-plan` and `/help` with a three-section plan. Both print the plan and the four services with every number, hours and "then press 4", and the check date; no header, navigation or buttons. The first print found two bugs, both fixed: the header still printed (the global `header` rule lost to the layout's `.header` class), and the check date had no year ("5 December"). A section's title now stays on the same page as its items. The footer's "Lumen is not a crisis service…" line prints, on purpose.

### Choices made while implementing

1. **One definition of whitespace: the Unicode `White_Space` property.** The API's trimming (pydantic's `strip_whitespace`) removes exactly those characters, checked over the Basic Multilingual Plane. JavaScript's `trim()` differs on two (it keeps U+0085 and removes U+FEFF), so the web app tests blankness with `/^\p{White_Space}*$/u` instead. AC-3's web test pastes an item of only U+0085, which the web app drops; a mutant uses `\s` instead and is caught.
2. **A `401` also leaves Edit mode at once,** besides the client loading the sign-in page, so nothing typed stays on screen while the page changes. The draft is never stored in web storage or passed to the mutation cache; AC-3's test checks all four places.
3. **`/auth/me` after a `403` is called directly,** not through the layout's `["me"]` query, so a failure there leaves Edit mode and its message as they are (the should-fix carried from the review of 363dda6). AC-3 tests it inside the real layout.
4. **Text past 300 code points is cut off,** whether typed or pasted, at a code point boundary. Edit mode doesn't refuse the whole change.
5. **No "Delete plan" button in the web app.** Removing every item and saving deletes the plan (Q16); the API's `DELETE` exists for a future account page. Edit mode has Add item, Remove, Save and Cancel; the plan's view has Edit and Print.
6. **The services show their check date** ("Numbers and hours checked on 5 December 2026."), so someone on an older build can judge them (from the review of 1e13ccc).
7. **The staleness test runs in its own job in `security.yml`,** next to `make audit`, so it runs on every pull request, every push to `master` and daily.
8. **`/help` opens with "If you are in immediate danger, call 112."** above the services; the empty plan on `/help` links to `/safety-plan`. Both are for the review.
9. **The plan's view shows only sections with items,** on `/safety-plan`, `/help` and in print; an empty plan shows the invitation instead. For the review: whether a crisis view should list every section, even empty.
10. **No mutant for "a rejected `PUT` that saves part of the plan"** (§4). FastAPI validates the whole body with pydantic before the handler runs, so no code path between a rejection and the database exists to mutate. AC-3's test still checks that the saved plan is unchanged after every rejection, which guards a future check moved into the handler. The nearest mutant, "an unknown key is dropped and the rest saved", is caught.
11. **AC-7's "every signed-in page" test lists the paths** rather than reading them from the router: the link lives in `AuthenticatedLayout`, so a new route inside it gets the link, and the mutant that drops it fails every path.

### For the owner to confirm, as Q17

The author's choices that §2.5 states as settled: a number may be grouped any way (`22 203 07 07`); both phone-boundary fixes together; the `N / 300` counter; "Add item" disabled at 20; blank items dropped rather than blocking Save; the edits kept, with Lumen's own message, when a save fails; edits lost when the session ends; the message's wording; and the automatic `GET /auth/me` on a `403`. Once confirmed, they move to §6 as Q17.

## 8. Open questions

None. Q14–Q16 came from the review of dda9132 and are decided in §6.
