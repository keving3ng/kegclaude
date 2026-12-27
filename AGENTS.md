## Code Review Rules

For human and AI reviewers (Gauntlet, Codex, Claude). Reviewers enforce `CLAUDE.md`, `AGENTS.md` and these rules. A nested `AGENTS.md` adds rules for its own folder, and the nearest one wins on conflict. Cite the rule when you flag something.

Every finding carries a command or test that reproduces it. A finding without one is unverified and does not block (`docs/review-finding-format.md` in kegclaude).

### Blockers (request changes)

- **Wrong behaviour**: the change does not do what the ticket asks, or breaks something that worked. Correctness comes before everything below.
- **Checks fail**: a test or `ruff check --config slopkit/ruff.toml` finding that the change introduces, or the change turns off, suppresses or loosens a check to get through.
- **Untested behaviour change**: new or changed behaviour with no new test, no cited existing test that would fail if it broke, and no stated reason it needs none; a bug fix without a regression test that names the bug and fails without the fix; or a new test that would pass without the change.
- **Unique coverage cut**: a contract, security or regression test removed or weakened without naming the deleted code it guarded, the retired contract, or another test that catches the same failure.
- **Secrets**: a key, token, password, `.env` value or credential in code, config, tests, logs, error messages or API responses.
- **Swallowed errors**: an empty catch, a catch that only returns, continues or ignores the error, or an error that is lost instead of returned, logged with context or shown to the user.

### Must fix (not blockers on their own)

- **Unrelated changes**: edits, refactors or new dependencies the ticket did not ask for. Ask for them to be removed, and suggest a follow-up ticket instead.
- **Test with no distinct failure**: a new test that catches no failure an existing test does not already catch. Cite the existing test and ask for the new one to be removed. Never ask for more tests without naming the failure that is not caught.
- **Extraction that hides the flow**: a new module or wrapper that only forwards calls, takes the caller's whole set of dependencies, or moves the order of steps or a decision out of the orchestrator (`docs/modular-orchestration.md` in kegclaude).

### Not blockers (comment only)

- Naming, wording and layout preferences that the linters do not enforce.
- Unverified findings.

### Repo rules

- **This repo has no CI**: run the tests for each folder the change touches with `python3 -m unittest discover -s <folder>`: `hooks/tests`, `scripts/tests` or `slopkit/tests` (the last needs `npm ci` in `slopkit/` once).
