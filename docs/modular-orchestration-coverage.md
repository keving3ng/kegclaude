# Coverage of the modular orchestration convention

AGENTCONFIG-55, checked 2026-12-27. Which repos get the rule in [modular-orchestration.md](modular-orchestration.md), and through which file.

**Result: not covered yet.** Of the 18 repos read, only kegclaude carries the rule in its own files. In every other repo it reaches only a Claude session whose `~/.claude/CLAUDE.md` imports `conventions.md`. No repo has a local rule that contradicts it.

## How it was checked

`AGENTS.md`, `CLAUDE.md` and the file list of each repo's default branch were read through the GitHub API, at the commit in the table. "Has the rule" means the file names `docs/modular-orchestration.md` or carries the "Extraction that hides the flow" bullet. No other repo was changed.

## The routes

| Route | Carries the rule | Evidence |
|---|---|---|
| Claude, session with Kevin's `~/.claude` | Yes, once the `~/code/kegclaude` checkout has commit 4aac04a | `conventions.md`, first Judgment line. The Mac itself was not checked |
| Claude, Bullpen coordinator | **No** | Bullpen gives each run its own home and `CLAUDE_CONFIG_DIR` (`src/coordinator/env.ts`, bullpen 920db16). In the run that wrote this doc, that directory had no `CLAUDE.md` or `conventions.md`, so only the repo's own files were loaded |
| Codex, writing | **No** | The block that workbench's `scripts/configure_codex.py` installs in `~/.codex/AGENTS.md` comes from `config/agent-instructions.md` (workbench 9c53360), which has no coding conventions. The Mac's installed file was not checked |
| Shared router for `~/code` | **No** | `workspace-router.md` in the wiki repo has no coding conventions |
| Gauntlet, reviewing | Only from a repo whose review section has the bullet | It passes the reviewer the `## Code Review Rules` section of the root `AGENTS.md` and no other instruction file (`src/review/rules.ts`, gauntlet bbbc65c) |

## Per-repo matrix

"Section" is `## Code Review Rules` in `AGENTS.md`. "Imports" means `CLAUDE.md` is the single line `@AGENTS.md`, so one edit to `AGENTS.md` serves both entry points.

| Repo | Commit | `AGENTS.md` | `CLAUDE.md` | Has the rule | Local rules that touch it |
|---|---|---|---|---|---|
| kegclaude | 55c5c47 | Section, from the base | Own text; does not point to `AGENTS.md` or `conventions.md` | `AGENTS.md` only | None |
| botkit | bdd748a | Section, own text | Imports | No | None |
| bullpen | 920db16 | Section, own text | Imports | No | None in `AGENTS.md`. Source of both worked examples |
| gauntlet | bbbc65c | Section, own text | None | No | Refactors outside the ticket are comment only |
| icloud-mover | 6b3974f | Section, own text | None | No | Refactors outside the change are comment only |
| keg-discord | 23cb27e | Section, own text | None | No | None |
| kegrun | 538d940 | Section, own text | Own text; does not import `AGENTS.md` | No | Refactors outside the ticket are comment only |
| kgeng.dev | 1027422 | Section, own text | Tells the reader to read `AGENTS.md` first | No | Client API calls must go through `src/services/` wrappers (exception below) |
| overpour | 413c980 | Section, own text | None | No | Domain modules stay free of DOM and timers; screens reach each other through `views/routes.js`. Compatible |
| partiful-api | ddb4335 | Section, from the base | Own text; does not import `AGENTS.md` | No | Base text from before the bullet was added |
| tv-but-better | 558b4f3 | Section, adapted from the base | None | No | "Small modules with clear responsibilities". Compatible |
| vball-tracker | 6652d83 | Section, from the base | Own text; does not import `AGENTS.md` | No | Base text from before the bullet was added |
| vivisualizer | 6226354 | Section, from the base | Own text; does not import `AGENTS.md` | No | Layer rules, and a 400-line file limit in lint (exception below) |
| workbench | 9c53360 | Section, own text | None | No | None |
| open-volleyball-analysis | 9d04148 | No section | Imports | No | None |
| vball-pipeline | 30e7b75 | No section | None | No | "Small flat functions". Compatible |
| boardroom | 64fdc53 | None | None | No | None: no agent file at all |
| coffer | 5d181a3 | None | None | No | None: only a README and `.gitignore` |

Whether Claude reads `AGENTS.md` in a repo with no `CLAUDE.md` was not tested.

### Read but not counted

- **bots**: bot specs, no code and no agent file. The rule has nothing to apply to.
- **stuj**: its `CLAUDE.md` says the repo is dead and must not be worked on. No change needed.

### Could not be read

GitHub answered "not found" to this run's access for jonas-config, jem and the prototype repos under `keg-protos`. Their coverage is unknown. Paused and archived repos were left out on purpose. Repos that are not tracked projects were not checked, apart from bots and the new vball-pipeline.

## Conflicts and exceptions

No conflicts were found. Two local rules win where they differ, as the convention says:

- **kgeng.dev** requires `src/services/` wrappers. A thin wrapper there is that repo's API boundary, not needless delegation.
- **vivisualizer** fails a file over 400 code lines. That limit is the repo's own lint rule. The convention sets no line count, and a long file is still not a reason to split by position. The shared slopkit config has a file limit too (`max-lines` in `slopkit/eslint/convention-rules.js`).

## New repos and prototypes

- **Ordinary new repos** start with nothing. boardroom, coffer and vball-pipeline have no review section, and two of them have no agent file.
- **Prototypes** are seeded from a starter template, `keg-protos/proto-template`, in Bullpen's design (`docs/superpowers/specs/2026-12-07-idea-to-prototype-design.md`). Keg pins the template by commit, so a change to it reaches new prototypes only after the pin moves. The template could not be read, so whether it carries the rule is unknown.

## What closes the gaps

All of this is outside a documentation run in kegclaude.

1. **Bullpen**: give code coordinators `conventions.md`, or its Judgment lines. One change covers every repo Bullpen writes to.
2. **Workbench**: decide whether `config/agent-instructions.md` should point Codex to `conventions.md`. One change covers Codex in every repo on that machine.
3. **Review sections**: copy the "Extraction that hides the flow" bullet from [code-review-rules-base.md](code-review-rules-base.md) into botkit, bullpen, gauntlet, icloud-mover, keg-discord, kegrun, kgeng.dev, overpour, partiful-api, tv-but-better, vball-tracker, vivisualizer and workbench. Sections with no Must fix list can hold it as a comment-only point.
4. **No section yet**: add the base section to boardroom, open-volleyball-analysis and vball-pipeline, and to coffer when it gets code.
5. **Prototype template**: add the base section, then move Keg's pin.
6. **Unreadable repos**: check jonas-config, jem and the `keg-protos` repos from a session that can read them.

After those land, repeat the check above and update the matrix.
