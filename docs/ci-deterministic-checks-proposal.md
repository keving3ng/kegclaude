# Proposal: deterministic checks in CI on Jonas runners, AI review for judgement only

AGENTCONFIG-36, 2026-12-14. A proposal for Kevin's review. Nothing was changed in any repo, runner or reviewer prompt. Implementation goes in follow-up tickets (listed at the end).

Follow-on to INFRA-160 (self-hosted CI runners on Jonas). Kevin's ask: once those runners work well, run far more CI and catch deterministic problems such as lint there instead of in manual AI review.

## Summary

- **Every push and PR runs the same fixed gate**: slopkit `self-check` and `check --base origin/main`, typecheck, unit tests and build, plus a browser smoke test where the repo has one.
- **The gate is required** before the factory merges or releases. A red gate stops the merge; nothing argues it past.
- **AI reviewers stop checking what the gate checks.** Their brief becomes design and judgement only: the `Judgment` section of [conventions.md](../conventions.md), whether the change does what the ticket asks, security reasoning, and whether the tests prove the behaviour.
- **Savings and CI minutes are not estimated with numbers yet.** This repo has no measurement of review tokens or CI run times, so inventing them would mislead. The method and the data to collect are below; the first follow-up ticket collects them.

## What this repo already gives us

| Piece | Where | What it does today |
|---|---|---|
| slopkit `check` and its ratchet | [slopkit/README.md](../slopkit/README.md) | Lints with Kevin's conventions as ESLint and ruff rules plus SLOP001 to SLOP005. Fails unless findings equal `slop-baseline.json` exactly. Inline suppressions are themselves findings. |
| `check --base origin/main` | same | Also fails if the baseline, lint config, rule settings or kit copy got looser than on `main`. |
| `self-check` | same | Verifies the vendored copy against its manifest. |
| CI template | [slopkit/templates/ci-step.yml](../slopkit/templates/ci-step.yml) | The `self-check` and `check --base` steps, with `fetch-depth: 0`. Step 7 of the adoption runbook says to add them to each repo's CI. |
| `slop.py proof` | slopkit `sloplib/proofblock.py` | Runs check and the repo's tests and prints the `## Proof` block. `code` changes must fill `change`, `slop`, `tests`; `fix` also `red/green`; `ui` needs `ui`; `runtime` needs `live`. |
| Convention ids | [conventions.md](../conventions.md) | Every rule with a bracketed id is a check. Only the `Judgment` section has no check. |
| lint-on-write hook | `hooks/` | Lints files as Claude writes them (shellcheck included), so most findings never reach a commit. |

So the dividing line between "machine checks" and "judgement" is already drawn in `conventions.md`. This proposal moves enforcement of the first half from reviewers to CI.

## The gate

One ordered job per push and per PR. Cheapest steps first so a lint failure costs seconds, not a full test run.

| Order | Step | Command | Required | Notes |
|---|---|---|---|---|
| 1 | Kit integrity | `python3 tools/slopkit/slop.py self-check` | yes | From `ci-step.yml`. |
| 2 | Lint and ratchet | `python3 tools/slopkit/slop.py check --base origin/main` | yes | From `ci-step.yml`. Needs `fetch-depth: 0`. Covers every bracketed rule in `conventions.md`, including SLOP010 (`strict: true`). |
| 3 | Typecheck | the repo's `tsc --noEmit` (TS) | yes, TS repos | ESLint's typed rules are not a full typecheck; a type error outside a linted rule still needs `tsc`. Python repos: no type checker is configured in the kit today; see open questions. |
| 4 | Unit tests | the repo's `proof.tests` commands from `slop.config.json` | yes | Same commands `slop.py proof` runs, so a ticket's Proof block and CI cannot disagree. |
| 5 | Build | the repo's build command | yes, where a build exists | Catches bundler and import-path failures that tests miss. |
| 6 | Browser smoke | the repo's smoke test | yes, where present | Only repos that already have one. Adding smoke tests to repos without one is out of scope here. |

### Exception: kit and config changes

The slopkit README says a change to the kit copy, lint config or rule settings "fails `check --base` on purpose. Kevin merges those by hand." Making step 2 required keeps that working: the factory cannot merge such a change, and Kevin's manual merge stays the only path. The follow-up must not add an automatic bypass for it.

## Per repo

The only repos this repository names are the three where the adoption runbook was dry-run (bullpen, workbench, vivisualizer) and kegclaude itself. `slopkit/repos.json` lists no repos yet, so this repo cannot say which repos are active, which already run slopkit in CI, or what CI each has today. The table records what is known and leaves the rest as questions for the first follow-up.

| Repo | slopkit adopted | Typecheck | Tests | Build | Browser smoke | Known from |
|---|---|---|---|---|---|---|
| bullpen | runbook dry-run only; unknown if committed | unknown | unknown | unknown | unknown | slopkit README |
| workbench | runbook dry-run only; unknown if committed | unknown | unknown | unknown | unknown | slopkit README |
| vivisualizer | runbook dry-run only; unknown if committed | unknown | unknown | unknown | unknown | slopkit README |
| kegclaude | n/a (source of the kit) | n/a | `python3 -m unittest discover -s slopkit/tests` (after `npm ci` in `slopkit/`), plus `hooks/tests`, `scripts/tests` and the Rust hook's `tests/` | n/a | n/a | this repo |
| other active repos | unknown | unknown | unknown | unknown | unknown | to list |

For kegclaude: the README says `scripts/render_env_reference.py` runs with `--check` "in CI", but this repo has no CI workflow file. Either that line is aspirational or CI lives elsewhere; the follow-up should settle it.

## Making the gate required for merge and release

- **Merge:** the factory merges only when the gate is green on the exact commit being merged. A gate that has not run counts as red.
- **Release:** the release step checks the gate result for the commit it is about to deploy. Bullpen's documentation-only projects (like this one) configure no gate and are unaffected.
- **Bullpen's own lifecycle prompt** currently tells some projects that they "configure no test or build gate". For projects that gain a gate, that wording changes to "the gate must be green before push", and the run waits for or reads the CI result instead of re-running the checks itself.
- **Runner outage:** if Jonas runners are down, the gate does not run and merges wait. Whether to allow a GitHub-hosted fallback is an open question for Kevin.

## Trimming AI review

What reviewers and review panels are asked today is not recorded in this repo, so the trim below is written against `conventions.md`, which is what they are meant to enforce.

**Remove from the reviewer brief** (the gate owns these):

- Every rule in `conventions.md` that has a bracketed id: TypeScript strictness, `any`, non-null assertions, imports and ordering, function size and nesting, magic numbers, vague names, floating promises and swallowed catches, the Python equivalents.
- Inline suppressions (`eslint-disable`, `noqa`, `type: ignore`): slopkit already reports them.
- "Do the tests pass", "does it build", "does it typecheck": read the gate result instead.
- Formatting and import style.

**Keep in the reviewer brief** (judgement):

- The `Judgment` section of `conventions.md`: one responsibility, names that explain intent, errors surfaced at the boundary, explicit state, no clever tricks, one concept per file, consistent patterns.
- Tests: do they go through public interfaces, cover each behaviour, and would they fail without the change. The gate shows tests pass; it does not show they test the right thing.
- Does the change do what the ticket asks, and nothing extra.
- Security and data-handling reasoning.
- Design: is this the right layer, does it add a new pattern without reason.

**Give the reviewer the gate result, not the job.** The reviewer prompt receives the gate's pass/fail and, on failure, its findings, so it does not spend tokens re-deriving them. A reviewer that spots a deterministic-looking problem files it as a check candidate using [slopkit/templates/check-ticket.md](../slopkit/templates/check-ticket.md), so the next occurrence is caught by the gate instead of by a person.

## Estimates: method, not numbers

Neither estimate can be given honestly from this repository. It holds no review-token counts, no review prompts and no CI timings, and INFRA-160's runner capacity is not recorded here. The first follow-up collects these.

**AI-review tokens saved**, per repo, over a recent window (for example the last 30 reviewed tickets):

1. From Bullpen's review transcripts, total tokens per review run (input and output).
2. Classify each finding the reviewers raised as *deterministic* (maps to a bracketed `conventions.md` id, a test or build failure, or a type error) or *judgement*.
3. Saved tokens ≈ tokens spent on deterministic findings and their fix-and-re-review rounds, plus the share of the review prompt that lists deterministic rules, times the number of reviews.
4. Report the result as a range; review prompt structure differs per panel.

**CI minutes on Jonas**, per repo:

1. Time each gate step locally or on a first Jonas run, for a warm cache and a cold one.
2. Minutes per month ≈ (pushes + PR updates per month) × gate minutes per run. Push counts come from git history.
3. Compare the total with the runner capacity INFRA-160 provides; decide concurrency and whether steps 4 to 6 run only on PRs if capacity is short.

## Open questions for Kevin

1. Which repos are "active" and in scope? This repo names only bullpen, workbench and vivisualizer.
2. If Jonas runners are down, should merges wait, or fall back to GitHub-hosted runners?
3. Python typecheck: add a type checker to the kit (none is pinned in `versions.json` today), or rely on ruff's annotation rules (ANN001, ANN201, ANN401)?
4. Should the gate run on every push to every branch, or only on PRs and on `main`? Bullpen pushes straight to `main`, so for Bullpen-run projects "before push" may mean a local `slop.py proof` plus CI on `main` with automatic revert on red.
5. Where do the reviewer and panel prompts live, so the trim can be made there?

## Follow-up work (not filed; listed for Kevin)

1. **Inventory:** list active repos, their current CI, test, typecheck, build and smoke commands, and fill in the per-repo table. Collect review-token and CI-timing data for the estimates.
2. **slopkit adoption** in each active repo that lacks it, following [slopkit/README.md](../slopkit/README.md) steps 1 to 8, and list each in `slopkit/repos.json`.
3. **CI workflow per repo** on Jonas runners: the six gate steps above.
4. **Required status:** branch protection or the factory's merge step requires the gate; the release step checks it.
5. **Bullpen lifecycle and reviewer prompts:** pass the gate result in, remove the deterministic items from the reviewer and panel briefs, keep the judgement items.
6. **kegclaude CI:** settle whether this repo should run its own tests and `render_env_reference.py --check` in CI, as the README implies.
