# No comments in our code

AGENTCONFIG-47. The rule is in `conventions.md`, and the kit enforces it as `keg/no-comment` (JavaScript and TypeScript) and `SLOP006` (Python, shell, YAML and Dockerfiles). A repo picks both up with `sync.py sync`, then `slop.py baseline --add-rule keg/no-comment --add-rule SLOP006`, so existing comments are counted and can only go down.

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
| Dockerfile `# syntax=`, `# escape=`, `# check=` and TypeScript `/// <reference>` lines | Directives a tool reads. They are not prose. |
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

## Agent instructions

`conventions.md` is imported by the global `CLAUDE.md` in every session (see the README), so its Comments section already tells every agent not to add comments. A one-line pointer in each active repo's `AGENTS.md` or `CLAUDE.md` is left to the per-repo sub-tickets.

## New projects (AGENTCONFIG-49)

AGENTCONFIG-49, 2026-12-23. That ticket asks for new projects to get the no-comment rule, its lint config and the agent instruction when they are created. **No new-project scaffold exists.** This run searched kegclaude's `main` and every saved `bullpen-saved/*` branch and found no template repo, scaffold or setup script that creates a repo. The same gap is recorded in [code-review-rules-base.md](code-review-rules-base.md#new-project-scaffold). As the ticket says to do when no scaffold exists, the run stopped there.

What a new project gets today:

- **Agent rule:** `conventions.md` already carries the no-comment rule in its Comments section. Every session imports it through the global `CLAUDE.md`, so an agent working in a new repo has the rule from the first session. No change was needed.
- **Lint config:** `slopkit/sync.py sync` seeds `eslint.config.js`, `ruff.toml` and `slop.config.json` from `slopkit/templates/` into a repo that already exists ([slopkit/README.md](../slopkit/README.md), "Adopt the kit in a repo"). It does not create the repo or its `AGENTS.md`. A repo that adopts the kit gets the no-comment rule with no extra step.

Left for a run that may change code or instruction files:

- Decide whether a scaffold should exist. If it should, build it to run `sync.py sync` and write an `AGENTS.md` that points at `conventions.md`. Then add a dry run: create a fresh project, add a commented file, and show `slop.py check` failing on it.

## Not covered

Rust has no kit check. Of the vendored and generated files, the scanner skips only `tools/slopkit/`; others are counted in a repo's baseline. Comment text inside `slopkit/tests/fixtures/` stays where a fixture exists to test a rule that reads comments.
