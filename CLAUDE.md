# CLAUDE.md

Conventions for working on Lumen. [PROJECT.MD](PROJECT.MD) is the source of truth for the product and architecture; feature specs live in [docs/specs/](docs/specs/); API contracts, recipes and known issues are in the [developer guide](docs/developer-guide.md).

Lumen is a personal wellbeing reflection app. It supports therapy and never replaces it, and it is also a portfolio project, so production-grade rigor is the point, not overhead.

## Commands

```bash
docker compose up -d --wait db     # PostgreSQL (dev db `lumen`, test db `lumen_test`, runtime roles)
uv run alembic upgrade head
make check                         # pre-commit on all files: ruff, mypy (strict), gitleaks, actionlint, uv lock
make audit                         # known vulnerabilities in uv.lock and web/pnpm-lock.yaml (OSV-Scanner, needs Docker)
make test                          # backend and web tests; integration tests skip if the db is down
make e2e                           # AC-9 in Chromium on :8001, against the test database
make mutate [GROUPS="auth rls"]    # mutation check; recreates lumen_test
make eval-extraction MODEL=x       # measure a local model (spec 006); needs Ollama running
make eval-redaction MODEL=x        # measure redaction with a local model (spec 011)
make eval-rehydration              # how the hosted model writes placeholders back (spec 012); sends synthetic text, costs money
make dev                           # API on :8000, Vite on http://localhost:5173
make run                           # FastAPI serves the built frontend at http://localhost:8000
make schema                        # regenerate web/src/api/schema.d.ts after changing the API
```

The shell is zsh on macOS. Quote globs that a tool matches itself (`grep -rn --include='*.py'`, `find . -name 'e2e*'`): an unquoted glob that matches no file is an error in zsh. Use BSD tools' flags (`sed -i ''`; `cat -A` doesn't exist).

## Workflow for every feature

Plugin skills never override this file: where one disagrees, follow this file and name the rule you followed.

1. **Spec first.** `docs/specs/NNN-name.md`, as a PR the owner approves before any code. It holds the scope, decisions, acceptance criteria as concrete examples, and open questions. Don't fill gaps with silent defaults: anything undecided goes in the open questions, and anything decided during implementation goes in an "Added during implementation" section for review.
2. **Tests first,** from the acceptance criteria. Show them failing for the right reason before implementing.
3. **Minimal implementation, then refactor.**
4. **Fault injection** for every significant code change or new feature:
   1. Deliberately introduce subtle bugs, memory leaks, race conditions, edge cases or common failure modes.
   2. Run the existing tests against them, and verify that the relevant tests go red.
   3. If they don't, refine the tests until they do.
   4. Revert every injected bug. None is ever merged.
   5. Fix any real issues found, then continue normal development and testing.

   Keep repeatable faults as mutants in `scripts/mutate.py` (`make mutate`). Security-critical code must have them.
5. **Review before every PR,** for every change, not only features:
   1. Commit, then run the `code-reviewer` agent (`.claude/agents/code-reviewer.md`) on the branch.
   2. Fix its blockers. For each "should fix", fix it or list it in the PR for the owner to decide.
   3. Commit and run it again: a review covers one commit, so every fix needs a fresh one.
   4. In the PR description, list its findings and what was done about each. "Consider" findings go under Known limitations / Future work.

   A hook (`.claude/hooks/review_gate.py`) blocks `gh pr create` until a review of HEAD ends with `VERDICT: READY <sha>` and none ends with `VERDICT: FIX FIRST <sha>`: a failed commit stays failed, so don't rerun the reviewer on it or narrow its prompt to get a pass. Run `gh pr create` on its own from the reviewed branch, with values in single quotes or a `--body-file`: the hook allows nothing else, so it blocks chained commands, a changed directory, another branch or repository (`--head`, `--repo`) and `gh api`, and it blocks when the remote branch holds commits HEAD doesn't. It also blocks any command whose text merely mentions opening a PR, such as a commit message: put that text in a file (`git commit --file=<path>`). It sees only Bash commands, so open PRs with `gh` and not through another tool such as a GitHub MCP server. It's a guardrail, not a security boundary. Never work around it, for example by editing `.git/claude-review/` yourself.

## Tests

Write the minimum number of tests; every test must mitigate a real production risk.
- Test behaviors through public inputs and outputs, never private methods or internals.
- Skip trivial code (getters, mappers, linear glue). When you skip something, justify why rather than testing it.
- Prefer critical branches to line coverage, and don't retest what a higher-level test already proves.
- Cover only the essential edge cases, with strong assertions on the complete output state.
- Mock only slow or non-deterministic dependencies. Time is injected (`now` or a clock), not mocked. Use the real PostgreSQL test database wherever the database is the behavior: constraints, RLS, grants, migrations.

## Design and code

- SOLID, without abstraction for its own sake. Inject collaborators (e.g. `AuthService` takes `Passwords` and `SessionPolicy`), and add a `Protocol` only for a real seam.
- Type-check with mypy in strict mode, not ty. Avoid `type: ignore`; type the code properly instead.
- Analytics are deterministic code. LLMs may interpret computed results but never produce them.

## Prompts

Write and change prompts as a senior prompt engineer and a staff engineer would: a prompt is code that a model runs, so it's specified, reviewed, measured and versioned. The owner stays in the loop.

1. **Frame it, then ask.** Before drafting, state the goal, the context and audience (the model, where it runs, the data's tier, the languages), the constraints and output format, and how success is measured (spec and evaluation set). Ask the owner up to 5 concise clarifying questions about anything ambiguous, each with a recommended answer. **Don't write the final prompt until the owner answers.**
2. **Then write a structured, ready-to-use prompt,** in clearly separated sections (headings or XML tags): purpose and who it serves, what to do, what to do when unsure, what never to do, the exact output format, and examples where they help.
3. **Report back:** what changed, the dev results with their misses, and any decision for the owner. A finding that needs a spec change goes to the owner before the held-out run, which happens once.

Practices (vendor guidance, checked 2026-11-19; see the developer guide's "Change a prompt" recipes):

- **Measure, don't guess.** Every shipped prompt has an evaluation set and bars in its spec. Tune on `dev` only, change one thing at a time, save every run's output, and measure the held-out split once. Report results whether or not they meet the bar.
- **Be clear and direct, and say why.** Explain what the output is for, say what to do rather than only what to avoid, and state how to handle uncertainty.
- **3 to 5 varied examples, all in the same format.** They're invented and never Tier 0: check that their names, wording and sentence frames appear nowhere in the evaluation set (grep each name, and compare each example with the entries), and never take anything from held-out entries.
- **Specify the output exactly, and validate it in code.** The parser is the gate and fails closed; never trust the model's format.
- **Test the layout on the target model.** Small local models react to formatting: the redaction prompt's headings made `gemma4:26b` wrap its JSON in a code block until the prompt forbade it.
- **Treat the input as data.** Separate it from the instructions, and tell the model never to follow instructions in it. That only lowers the risk, so the code that reads the reply must stay safe whatever the model writes.
- **Mind latency.** Every word of the prompt and its examples is processed on every call, so check the 95th percentile after adding to it.
- **Where prompts live.** Prompt wording lives in a `prompts/` folder in the package that uses it (e.g. `src/lumen/suggestions/prompts/`), one file per version, not in code (spec 011 §4). Changing a measured prompt, anchor or starter tag fails a test until it's measured again (`measured_prompt.json` in its evaluation folder, `evals/<name>/`).

## Database and security invariants

- **Three database roles.** `lumen_app` touches user data, always through RLS: use `user_transaction(...)` from `lumen.db.scope`. `lumen_auth` touches `users` and the `auth` schema. The owner `lumen` runs migrations and dev tooling only.
- **Every new user-data table** needs a `user_id` column, forced RLS with a `user_isolation` policy (`USING` and `WITH CHECK`), and explicit grants, all in its migration.
- **No credentials in migrations.** Role logins live only in `docker/postgres/init/02-app-roles.sql`. `.env` is gitignored; document new settings in `.env.example`.
- **Content-Security-Policy.** Pages load only from Lumen's own origin (`lumen.api.middleware`). Don't add inline script or style, or third-party sources; a change to the policy needs the owner's approval.
- **Time.** The API and database stay in UTC. The web app shows dates and times through `web/src/lib/dates.ts`: instants in the browser's timezone, calendar days never converted.
- **Privacy.** Never store IP addresses. Raw journal text stays local (Tier 0); a hosted LLM only ever sees redacted or aggregated data.
- **Local models.** Free-text check-ins are Tier 0 and never saved. A person's personal context is Tier 0 too: saved, but only ever shown to the local model. Every call to a local model goes through `lumen.privacy.local_model` (suggestions and redaction share it), which talks only to a loopback address, refuses cloud models, ignores proxy settings and doesn't follow redirects, and Ollama runs with cloud features off. Keep it that way.
- **Hosted models.** Every hosted call goes through `lumen.privacy.hosted` (spec 012): it checks local-only mode, redacts the text itself, commits the audit row before sending, and fails closed. Nothing else imports the hosted client, and a test enforces it.
- **Dependencies.** CI fails on any known vulnerability in either lockfile (`make audit`, on every change and daily) and on new CodeQL alerts. Fix by upgrading. Only when that's impossible, add an exception to `osv-scanner.toml` that says why it can't be exploited in Lumen, with an `effectiveUntil` at most three months away. Never drop a lockfile from the scan or pin an older scanner to get green.
- **Logging.** Only `EventLog` (`lumen.api.event_log`) writes logs, and only allowlisted fields: never exception messages, request content or user IDs. PostgreSQL's error messages repeat query values, so `hide_parameters` isn't enough.

## Git and GitHub

- Every change goes on a branch with a PR. `master` is protected: CI must pass and be up to date, and conversations must be resolved. Never bypass this with `--admin`.
- Merge with merge commits, not squash, and only after the owner approves. Branches are deleted automatically on merge.
- Don't merge a PR whose head is another open PR's branch until that one is merged; deleting its base branch closes it.
- Pin GitHub Actions to commit SHAs.
