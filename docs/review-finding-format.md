# Review finding format: every finding carries a reproduce command

AGENTCONFIG-40, 2026-12-15. From the `interrogate` row of [pstack-research.md](pstack-research.md) ("Keep the rule 'a finding needs a command that reproduces it'"), item 3 of its integration shape, approved by Kevin 2026-12-14.

## The rule

A review finding comes with a command or test that shows the problem. A finding without one is labelled **unverified** and does not block the change.

Why: a finding someone can re-run can be checked in seconds and cannot be argued away. A finding with no command is an opinion; it may still be worth reading, but it should not stop a merge on its own.

## Where it applies

- **Every Claude Code session**, through the `Judgment` section of [conventions.md](../conventions.md). Every session loads `conventions.md` (see README), so the line there reaches the `code-review` plugin's reviews and any review a coordinator or subagent writes.
- **Bullpen's review step.** Its prompt and result schema are not in this repository, so they could not be changed here. The fields below are the schema to add there; that change is a follow-up in the Bullpen repository.

## Fields for each finding

| Field | Required | What goes in it |
|---|---|---|
| `title` | yes | One line: what is wrong. |
| `file`, `line` | yes | Where it is. |
| `reproduce` | yes, may be empty | A command or test that a reader can run from the repo root to see the problem: a failing test, a script call, a `grep`, a `curl` against a local server. Not a description of steps. |
| `expected` | when `reproduce` is set | What the command shows today that proves the finding (the failing assertion, the wrong output, the exit code). |
| `status` | yes | `verified` when the reviewer ran `reproduce` and saw `expected`; `unverified` when `reproduce` is empty or was not run. |
| `blocking` | yes | Can be `true` only when `status` is `verified`. An `unverified` finding is always `false`. |

Rules for the reviewer:

- Run the command before marking a finding `verified`. Writing a command you did not run makes the finding `unverified`.
- If the problem cannot be shown by a command (naming, design, a missing test), say so and leave it `unverified`. It is still reported, as advice.
- If the command, when run, does not show the problem, the finding is `unverified`.

## Sample review

Illustrative only: the change, file and test names below are made up to show the format and do not exist in any repo.

```markdown
## Review: "retry uploads on timeout"

### 1. Retry loop never stops on a permanent 4xx (verified, blocking)
- File: src/upload/retry.ts:42
- Reproduce: `npx vitest run src/upload/retry.test.ts -t "stops on 403"`
- Expected: the test times out after 5000 ms; `retryUpload` is called more than 3 times.
- Status: verified (ran it; timed out with 41 calls)
- Blocking: yes

### 2. Backoff delay ignores the Retry-After header (verified, blocking)
- File: src/upload/retry.ts:57
- Reproduce: `grep -n "Retry-After" src/upload/retry.ts`
- Expected: no output; the header is never read.
- Status: verified (ran it; no output)
- Blocking: yes

### 3. `doUpload` could be named for what it uploads (unverified, not blocking)
- File: src/upload/client.ts:12
- Reproduce: none (naming; no command can show it)
- Status: unverified
- Blocking: no
```

The same findings as JSON, for a review step that returns structured results:

```json
[
  {
    "title": "Retry loop never stops on a permanent 4xx",
    "file": "src/upload/retry.ts",
    "line": 42,
    "reproduce": "npx vitest run src/upload/retry.test.ts -t \"stops on 403\"",
    "expected": "test times out after 5000 ms; retryUpload called more than 3 times",
    "status": "verified",
    "blocking": true
  },
  {
    "title": "doUpload could be named for what it uploads",
    "file": "src/upload/client.ts",
    "line": 12,
    "reproduce": "",
    "expected": "",
    "status": "unverified",
    "blocking": false
  }
]
```

## Follow-up

- **Bullpen repository:** add the fields above to the review prompt and result schema, and stop a finding with `status: unverified` from blocking a ticket. Not done here; this repository holds no Bullpen code or prompts.
