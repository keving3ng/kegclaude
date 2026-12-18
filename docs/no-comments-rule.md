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

## Open questions

- `slopkit/tests/test_conventions.py` caps `conventions.md` at 66 lines and 3,889 bytes. The file was already over both before this change (67 lines, 4,499 bytes); this change adds bytes. The cap, or the file, needs a decision.
- Whether a license header some repo may need counts as an exemption. None was found in this repo.
