# Base Code Review Rules for every repo

AGENTCONFIG-51, 2026-12-18. Every repo's `## Code Review Rules` section in `AGENTS.md` starts from the base below. Gauntlet's reviewers and Codex both read that section (GAUNTLET-11). Each repo adds its own rules under the base, and only where it needs them. A repo with simple needs keeps the base as it is, or close to it.

## The base section

Copy everything inside the fence into the repo's `AGENTS.md`. Fill in `<check command>` with the repo's CI or test command, or remove that line if the repo has no checks.

```markdown
## Code Review Rules

For human and AI reviewers (Gauntlet, Codex, Claude). Reviewers enforce `CLAUDE.md`, `AGENTS.md` and these rules. A nested `AGENTS.md` adds rules for its own folder, and the nearest one wins on conflict. Cite the rule when you flag something. Lint, typecheck and tests already run in `<check command>`: do not repeat their findings, and review what they cannot see.

Every finding carries a command or test that reproduces it. A finding without one is unverified and does not block (`docs/review-finding-format.md` in kegclaude).

### Blockers (request changes)

- **Wrong behaviour**: the change does not do what the ticket asks, or breaks something that worked. Correctness comes before everything below.
- **Checks fail**: a CI step or `<check command>` fails, or the change turns off, suppresses or loosens a check to get through.
- **Untested behaviour change**: new or changed behaviour with no new test, no cited existing test that would fail if it broke, and no stated reason it needs none; a bug fix without a regression test that names the bug and fails without the fix; or a new test that would pass without the change.
- **Unique coverage cut**: a contract, security or regression test removed or weakened without naming the deleted code it guarded, the retired contract, or another test that catches the same failure.
- **Secrets**: a key, token, password, `.env` value or credential in code, config, tests, logs, error messages or API responses.
- **Swallowed errors**: an empty catch, a catch that only returns, continues or ignores the error, or an error that is lost instead of returned, logged with context or shown to the user.
- **Unknown shown as fine**: a failed, partial or unreadable result (a non-OK response, a non-zero exit, a wrong shape, a capped read) treated as zero, none, healthy, saved, sent or done.
- **Missed path**: a changed status, write or message left wrong after a failure, retry or restart, or a sibling path the reviewer shows has the same bug or now disagrees with the change.

### Must fix (not blockers on their own)

- **Unrelated changes**: edits, refactors or new dependencies the ticket did not ask for. Ask for them to be removed, and suggest a follow-up ticket instead.
- **Test with no distinct failure**: a new test that catches no failure an existing test does not already catch. Cite the existing test and ask for the new one to be removed. Never ask for more tests without naming the failure that is not caught.
- **Extraction that hides the flow**: a new module or wrapper that only forwards calls, takes the caller's whole set of dependencies, or moves the order of steps or a decision out of the orchestrator (`docs/modular-orchestration.md` in kegclaude).

### Not blockers (comment only)

- Naming, wording and layout preferences that the linters do not enforce.
- Unverified findings.

### Repo rules

Rules for this repo only, added below the base where needed.
```

## What counts as a blocker

A blocker is a verified finding in the Blockers list: the reviewer ran the command and saw the problem. A Must fix finding asks for a change but does not stop a merge on its own. Anything else is a comment. This matches [review-finding-format.md](review-finding-format.md): a finding without a reproduce command is unverified and does not block.

## Where each base rule comes from

The base holds the six rules the ticket names, plus two from the bug review of 27 Dec 2026 (AGENTCONFIG-64). All but the first are already in [conventions.md](../conventions.md) (`Judgment`, `Error Handling`) or in at least one of the four repo sections read for this doc (see Sources).

| Base rule | Already in |
|---|---|
| Correctness first | Ticket. Not stated as a review rule in any of the four repo sections. |
| No unrelated changes | overpour, vivisualizer and kegrun list refactors outside the ticket as comment only, not blockers; kegrun blocks a new runtime dependency the ticket did not ask for. The base puts unrelated changes under Must fix, between those two (see open questions). |
| A test for each behaviour change | conventions.md `Tests`; overpour, kgeng.dev, vivisualizer and kegrun all block a bug fix without a regression test. |
| Test value: cited test or stated no-test reason accepted, unique coverage kept, no test with no distinct failure | [test-value-rules.md](test-value-rules.md) (AGENTCONFIG-53), building on conventions.md `Tests`. |
| No secrets in code or logs | All four repo sections. |
| Errors surfaced, not swallowed | conventions.md `Error Handling` and Judgment ("Surface errors at the boundary"); overpour and vivisualizer. |
| Unknown shown as fine | conventions.md Judgment `Unknown is not empty`. |
| Missed path | conventions.md Judgment `Every path of a change`. |
| What counts as a blocker | The Blockers / Not blockers split all four repos use, plus [review-finding-format.md](review-finding-format.md). |

## How a repo adds its own rules

- Keep the base text. Add repo rules under `### Repo rules`, or as more bullets under Blockers or Must fix, or in a `### Tests expected` list, the way kgeng.dev and vivisualizer do.
- Add a rule only for something the base does not cover, such as a protected secret name, a data migration, a security boundary or a screen that needs screenshots.
- A rule that a lint or test can enforce goes in the lint or test, not in the section (conventions.md: "A rule that can be a lint becomes a lint").
- A repo with no special rules keeps the base and only fills in `<check command>`.

## New-project scaffold

The ticket asks for this section to go into the new-project scaffold. **No scaffold exists yet.** AGENTCONFIG-49 searched kegclaude's main branch and saved branches on 2026-12-18 and found no template repo, scaffold or new-project setup script. This run found none either. The closest thing is `slopkit/sync.py`, which copies lint config from `slopkit/templates/` into a repo that already exists ([slopkit/README.md](../slopkit/README.md)). It does not create `AGENTS.md`.

When a scaffold is built, its `AGENTS.md` template should hold the base section above and link back to this doc. That has to be done by whoever builds the scaffold. This doc cannot add the link because the scaffold does not exist.

Update, 2026-12-27 (AGENTCONFIG-55): Bullpen's prototype design names a starter template for prototypes only, `keg-protos/proto-template`. It could not be read, so whether it has the base section is unknown. Ordinary new repos still have no scaffold.

## Existing repo sections and the review-rules tickets

Read with `gh api` on 2026-12-18 (`AGENTS.md` on each repo's default branch):

| Repo | Has `## Code Review Rules` | Notes |
|---|---|---|
| overpour | yes (POUR-72) | Blockers, Tests expected, Not blockers |
| kgeng.dev | yes (SITE-89) | Blockers, Must fix, Tests expected |
| vivisualizer | yes | Blockers, Must fix, Tests expected, Not blockers |
| kegrun | yes | Blockers, Tests expected, Not blockers |
| bullpen, workbench, vball-tracker, keg-watch, boardroom, matchamap | no | |

A newer check of these and other repos, from 2026-12-27, is in [modular-orchestration-coverage.md](modular-orchestration-coverage.md).

Each existing section, and each new one, can be rewritten as the base plus the rules that apply only to that repo.

## Open questions

1. The ticket mentions 10 existing review-rules tickets. Their ids and text are in Workbench, which this run could not read, so they are not listed here. Each of those tickets should start from this doc.
2. Should unrelated changes block? The existing repo sections treat unrelated refactors as comments only, so the base lists them under Must fix. Moving that bullet to Blockers would make them block in every repo.

## Sources

- The ticket (AGENTCONFIG-51) and the GAUNTLET-11 reference in it. GAUNTLET-11's text was not available to this run.
- [conventions.md](../conventions.md): `Error Handling`, and Judgment lines on errors, tests and review findings.
- [review-finding-format.md](review-finding-format.md): reproduce commands, and verified vs unverified findings.
- [pr-auto-merge-proposal.md](pr-auto-merge-proposal.md): Bullpen's proposed PR reviewer reads `AGENTS.md` "Code Review Rules" where present.
- `AGENTS.md` in overpour, kgeng.dev, vivisualizer and kegrun, read on 2026-12-18.
