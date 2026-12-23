# No comments in our code

AGENTCONFIG-47, 2026-12-18. This doc holds the shared rule. The `conventions.md` line is live. The lint rule, its test and the agent instruction in each repo are code or instruction files, which this run could not change. They are written up below so that a run allowed to change code can build them as specified.

## Why

Kevin, 2026-12-18: comments let agents explain away a hacky or incorrect choice ("it's easier this way"). The fix is to ban comments in our code, not to annotate the excuse.

## The rule

Code, tests, shell scripts, YAML and Dockerfiles carry no comments and no docstrings. Rewrite the code until it needs no explanation. A reason or a shortcut goes on the ticket, not in the file.

Docstrings count as comments. They can carry the same excuse, and the kit already reads them together with `#` comments (`slopkit/sloplib/pycomments.py`).

Comments that cite a ticket id are not exempt. Today `keg/comment-ticket` and SLOP001 accept a shortcut comment when it names a ticket. Under this rule the ticket keeps the reason and the comment goes.

## Exemptions

These are the only exemptions:

| Exempt | Why |
|---|---|
| Shebang lines (`#!/usr/bin/env python3`) | The OS needs them to run the file. They are not prose. |
| Generated files | A tool writes them. Fix the generator, not its output. |
| Vendored files, such as a repo's `tools/slopkit/` copy | `sync.py` writes the copy. The rule applies to the source in kegclaude. |
| Markdown and text documentation | Docs are prose by design. They are not comments in code. |

A suppression comment (`eslint-disable`, `noqa`, `type: ignore`) is never exempt. The kit already reports those as findings.

## Removing existing comments

For each comment in an active repo:

1. If it justifies a choice or reads like an excuse ("for now", "easier this way", "workaround"), check that the code is correct. If it is not, fix the code. Then delete the comment.
2. If the code is already correct, delete the comment.
3. If the comment explains code that is hard to follow, rewrite the code (names, smaller functions) so it reads without the comment, then delete it.

One sub-ticket per active repo does this, and adopts the lint rule in that repo. Paused and archived projects are skipped: space, filmdiary, watch, kwant, map and vivoot. Related tickets: MAP-14, BULLPEN-105 (TODO and "for now" only), AGENTCONFIG-24 (the comment-ticket rule), VIVI-88 (justification comments).

## Lint rule (for a run that may change code)

Not built yet. What it should be, in the kit's existing pattern (see `slopkit/README.md`, "Change the kit"):

- **TypeScript:** a new rule `keg/no-comment` in `slopkit/eslint/rules/`, enabled in `slopkit/eslint/convention-rules.js`. It reports every comment from `context.sourceCode.getAllComments()`, the way `slopkit/eslint/rules/comment-ticket.js` reads them, except a shebang.
- **Python:** a new kit check in `slopkit/sloplib/pychecks.py`, numbered after the last one in use, that reports every `#` comment and docstring found by `slopkit/sloplib/pycomments.py`, except a shebang on line 1.
- **Shell, YAML, Dockerfiles:** the same check over the `#` comments `slopkit/sloplib/linecheck.py` already reads for SLOP001.
- **Fix guidance:** an entry for each new rule id in `slopkit/guidance.json`, which `slopkit/tests/test_guidance.py` requires. Suggested text: "Delete the comment. If it explains a choice, check the code is correct and fix it if not. If the code needs explaining, rewrite it so it does not. A reason or a shortcut goes on the ticket."
- **Test:** a commented file fails and a clean file passes. In the TypeScript fixture project that is a new `slopkit/tests/fixtures/ts-project/src/violations/` file listed in `expected-violations.json`, with `src/clean.ts` still passing; a rule test next to `slopkit/tests/js/comment-ticket.test.mjs`; and cases in `slopkit/tests/test_pychecks.py` for Python.
- **conventions.md:** once the rule exists, move the bullet out of Judgment into a section that cites the new rule ids, and update `slopkit/conventions-map.json` to match, as `slopkit/tests/test_conventions.py` requires.
- **Overlap:** the new rule covers everything `keg/comment-ticket`, SLOP001 and ruff `ERA001` (commented-out code) report. Whether to retire them or keep them for their more specific messages is a choice for that run. Their guidance text tells agents to put a ticket id in the comment, which contradicts this rule and should change.
- **Rollout:** each repo picks the rule up with `sync.py sync`, then `slop.py baseline --add-rule RULE`, so existing comments are counted and can only go down.

## Agent instructions

`conventions.md` is imported by the global `CLAUDE.md` in every session (see the README), so its bullet already tells every agent not to add comments. A one-line pointer in each active repo's `AGENTS.md` or `CLAUDE.md` is left to the per-repo sub-tickets.

## New projects (AGENTCONFIG-49)

AGENTCONFIG-49, 2026-12-23. That ticket asks for new projects to get the no-comment rule, its lint config and the agent instruction when they are created. **No new-project scaffold exists.** This run searched kegclaude's `main` and every saved `bullpen-saved/*` branch and found no template repo, scaffold or setup script that creates a repo. The same gap is recorded in [code-review-rules-base.md](code-review-rules-base.md#new-project-scaffold). As the ticket says to do when no scaffold exists, the run stopped there.

What a new project gets today:

- **Agent rule:** `conventions.md` already carries the no-comment bullet under Judgment. Every session imports it through the global `CLAUDE.md`, so an agent working in a new repo has the rule from the first session. No change was needed.
- **Lint config:** `slopkit/sync.py sync` seeds `eslint.config.js`, `ruff.toml` and `slop.config.json` from `slopkit/templates/` into a repo that already exists ([slopkit/README.md](../slopkit/README.md), "Adopt the kit in a repo"). It does not create the repo or its `AGENTS.md`. The no-comment lint rule is not built yet (see "Lint rule" above). Once it is in the kit, a repo that adopts the kit picks it up through those templates with no extra step.

Left for a run that may change code or instruction files:

1. Build the lint rule as specified above.
2. Decide whether a scaffold should exist. If it should, build it to run `sync.py sync` and write an `AGENTS.md` that points at `conventions.md`. Then add a dry run: create a fresh project, add a commented file, and show `slop.py check` failing on it.

## Open questions

- `slopkit/tests/test_conventions.py` caps `conventions.md` at 66 lines and 3,889 bytes. The file was already over both before this change (67 lines, 4,499 bytes); this change adds bytes. The cap, or the file, needs a decision.
- Whether a license header some repo may need counts as an exemption. None was found in this repo.
- Whether test inputs count as an exemption. The audit below found two cases that must keep comment text: fixture files under `slopkit/tests/fixtures/` that test a comment rule, and strings in tests such as `"# TODO: handle UTF-8\n"`. Strings are not comments, so a parser-based rule skips them. The fixture files are real comments. They need either a row in the exemptions table or an ignore path in the rule's config. Until Kevin decides, the table above stays the full list.

## kegclaude audit (AGENTCONFIG-48)

AGENTCONFIG-48, 2026-12-18. That ticket asks to delete the comments in this repo and build the lint rule above. Both are code changes, which the run that picked it up could not make. It did the read-only part: it listed the comments and checked each one that justifies a choice against its code. The run that edits code can use this list. It must still remove the comments, build the rule and its test, and run the tests.

### What is there

About 300 comment and docstring lines in tracked code files, outside `slopkit/tests/fixtures/`. Most are `//` and `#` comments in `slopkit/eslint/`, `slopkit/sloplib/`, `slopkit/ruff.toml` and `scripts/`, docstrings in the Python files, `///` and `//!` doc comments in `hooks/lint-on-write-rs/`, and a usage header in `scripts/verify_session_load.sh`. Strings in the tests that contain comment text, such as `"# TODO: handle UTF-8\n"` in `slopkit/tests/test_pychecks.py`, are test inputs, not comments, and stay. The fixture files under `slopkit/tests/fixtures/` that must contain comments to test a rule stay too. Neither case is in the exemptions table above, so the lint rule needs to treat them as test data.

`#[test]` and `#[cfg(test)]` in the Rust files are attributes, not comments.

### Justification comments checked

| Where | What it justifies | Verdict |
|---|---|---|
| `hooks/lint-on-write-rs/src/lib.rs:79` | `let _ = sender.send(outcome)` drops the send error | Correct. The send fails only when `collect_stdout` has already timed out and dropped the receiver, and the child is then killed. Delete the comment. |
| `scripts/render_docs.py:175` | A line no branch handles is emitted as its own paragraph | Correct. It happens for a line starting with `\|` that is not followed by a table separator. Without it the loop would not advance. Delete the comment; a named helper can make the reason plain. |
| `slopkit/eslint/convention-rules.js:18` | Class components with `componentDidCatch` or `getDerivedStateFromError` are allowed | Correct. The selector excludes only those classes. Delete the comment; the constant name `NOT_AN_ERROR_BOUNDARY` already says it. |
| `slopkit/eslint/convention-rules.js:21` | `node:test` calls may leave their promise unawaited | Correct as configured. Delete the comment. |
| `slopkit/eslint/convention-rules.js:23` | Numbers allowed in template literals | Correct as configured (`allowNumber: true`, everything else false). Delete the comment. |
| `slopkit/eslint/convention-rules.js:123-124` | Magic numbers, `require-await`, repeated strings and function length are off in test files | Matches the config below it. Delete the comment. |
| `slopkit/eslint/rules/no-swallowed-catch.js:10` | A `throw` inside a nested function does not count | Correct. `containsThrow` stops at function nodes. Delete the comment. |
| `slopkit/eslint/rules/no-vague-name.js:3-4` | Property keys and imports are not checked | A scope choice, stated in the rule. Delete the comment; the reason belongs on the ticket that made the rule. |
| `slopkit/eslint/rules/markers.js:3-4` | Lower-case `todo` and `hack` count only as tags | Backed by `slopkit/tests/fixtures/marker-cases.json` and the cases in `slopkit/tests/js/comment-ticket.test.mjs`. Delete the comment. This rule may be retired by the new one (see Overlap above). |
| `slopkit/ruff.toml:23-25` | RUF001 to RUF003 ignored; TRY400 not selected | The ignore list matches. The TRY400 line describes a choice in other repos (workbench, botkit) and cannot be checked from here; TRY400 is simply absent from `select`, so the line has no effect. Delete the comments. |
| `slopkit/ruff.toml:29` | `do_[A-Z]*` names are exempt from pep8-naming | Correct: `http.server` dispatches on `do_GET` and the like. Delete the comment. |
| `slopkit/sloplib/pynames.py:64,71` | `visit_Attribute` and `visit_Name` break the naming rule | The names are required by `ast.NodeVisitor`. The comment is not a suppression, so deleting it changes no lint result. Ruff was not installed in this run, so whether `N802` reports these two names was not checked. |
| `scripts/tests/test_verify_session_load.py:18-19` | `workspace-router.md` headings are expected but not read in CI | Matches `EXTERNAL_FILES`. Delete the comment. |
| `slopkit/tests/test_conventions.py:26` | `MAX_LINES = 66`, `MAX_BYTES = 3889` | Stale. `conventions.md` is 67 lines and 4,825 bytes on 2026-12-18, so the cap no longer holds (see Open questions). Decide the cap, then delete the comment. |
| `scripts/check_live_instructions.py:31` | `BLOCKING_TICKETS_BY_COMMIT` lists commits still awaiting Kevin's review | All three commits are on `origin/main`. Whether they are still unreviewed was not checked; if they are reviewed, the table is stale. |

No comment was found that hides wrong code. The two stale ones are the size cap in `test_conventions.py` and possibly the review table in `check_live_instructions.py`.

### Re-check on 2026-12-22

Since the audit, six code files have been added on `main`. No other code file has changed, so the table above still holds. The new files are `hooks/bash_guard.py`, `hooks/detect_correction.py`, `hooks/tests/test_bash_guard.py`, `hooks/tests/test_detect_correction.py`, `skills/correction-to-check/ticket.py` and `skills/correction-to-check/test_ticket.py`. A tokenizer and AST scan found no `#` comments and no docstrings in them. The only exceptions are the shebang lines at the top of the three scripts, and those are exempt. These files need no clean-up. `conventions.md` is now 67 lines and 4,983 bytes, so it is still over the cap in `test_conventions.py`.

### Test state on 2026-12-18

`python3 -m unittest discover -s tests` in `slopkit/` ran 86 tests: 4 failures and 2 errors. All six report that the kit's dev dependencies are missing (`npm ci` in `slopkit/` was not run), so the conventions size cap above was not tested in this run. Ruff and cargo were not installed, so the Python lint and the Rust tests did not run.
