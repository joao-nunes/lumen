---
name: spec-self-check
description: "Checks a Lumen spec change before it is committed for review: cited claims, cross-references, acceptance examples and agreement with CLAUDE.md. Use after editing anything in docs/specs/ and before running the code-reviewer agent on it."
---
# spec-self-check

The code-reviewer agent reviews one commit, and every fix needs a new commit and a new review. Catch what you can yourself first. Run each check on the changed spec and fix what it finds before committing.

1. **Cited claims.** Every factual claim that cites a source (a URL, a PROJECT.MD section, another spec) must be stated by that source. Open the source and find the words. If it isn't there, quote a source that says it, or flag the claim for the owner. Never credit one page with what another page says.
2. **Cross-references.** If you moved, renamed, emptied or renumbered a section, a question (Q-number) or an acceptance criterion, search every tracked file for the old reference, code, tests and evals included, since their comments cite spec sections too (`git grep -n '§8\b\|Q11'`), and update each match.
3. **Acceptance examples.** For each acceptance criterion you added or changed, name one plausible wrong implementation (an off-by-one, a fixed number of days in place of calendar months, a link that keeps a prefix) and check that at least one example makes it fail. Add an example if none does.
4. **CLAUDE.md agreement.** Any rule the spec states that CLAUDE.md also covers (examples, evaluation splits, tests, logging, privacy tiers) must be at least as strict as CLAUDE.md. If it deliberately differs, say so in the spec and list it for the owner.
5. **Status and decisions.** The status line, the decisions table and the open questions agree: no question is both decided and open, and every decision the owner did not make is in "Added during implementation" or the open questions.

Report what each check found in one line, then commit and run the code-reviewer agent.
