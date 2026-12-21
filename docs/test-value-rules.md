# Test-value rules for authors and reviewers

AGENTCONFIG-53, 2026-12-20. One set of rules for deciding whether a test is worth adding or keeping, used the same way by whoever writes a change and whoever reviews it. Claude, Codex and human reviewers read the same text.

It builds on the shared testing rules in [conventions.md](../conventions.md) (the `Tests` line under Judgment, first added on 2026-12-07 in commit 547826f). This doc takes those rules to be the output of AGENTCONFIG-3; the AGENTCONFIG-3 ticket text and the source doc this ticket cites (DOC-D66AC4222F91) are not in this repository, so the wording of their terms below is this doc's reading of them (see [Open questions](#open-questions)).

## The rules

### 1. Name the distinct observable failure

Every new test names one failure that someone could observe: a wrong return value, a wrong exit code, a wrong response, a wrong screen, a leaked secret, a broken contract with another program. "Covers `parseCounts`" is not a failure. "`proof` reports 0 failed when pytest prints `1 error`" is.

The failure must be **distinct**: no test that already exists would fail if that failure happened.

### 2. Check existing coverage first

Before writing the test, search the repo's tests for one that already catches the failure: by the function or command name, by the error text, and by the behaviour. Then do one of three things, and write down which in the ticket or PR:

| Outcome | What the author writes | What the reviewer accepts |
|---|---|---|
| **New test** | The failure it catches, and that no existing test catches it | Red/green proof (rule 3) |
| **Cited existing test** | The test that already fails if this behaviour breaks: file and test name | The cited test exists and would fail. A reviewer may run it against the parent commit to check |
| **Justified no-test** | Why no test is needed: the code is trivial, framework or constant code (conventions.md `Tests`), the change has no observable behaviour (rename, wording in docs), or the behaviour is already enforced by a type, lint or schema check named in the note | The reason fits one of these, and the change really has no other observable behaviour |

A cited test or a justified no-test path is a complete answer. The reviewer does not ask for a new test on top of it.

### 3. Prove a new test with red/green

A new test must fail without its change and pass with it (conventions.md `Tests`). In a repo with slopkit, `slop.py proof` records this (see [Safe red/green example](#safe-redgreen-example)). It counts as proven only when the command fails on the parent commit and passes on the current tree. Read the saved red output to confirm the test failed **for the named failure**, not because of an import error, a missing file or a typo.

### 4. Protect unique contract, security and regression coverage

A contract test (the shape another program depends on), a security test (secrets, auth, input that crosses a trust boundary) or a regression test (named after a bug) is removed or weakened only when one of these is stated:

- the code it guarded was deleted, or
- another named test fails for the same failure (so the coverage is not unique), or
- the contract was retired, and the ticket that retired it is named.

Trimming for size, speed or overlap never removes the only test for one of these failures. This tightens the existing conventions.md line ("cut only with a stated reason") by saying which reasons count.

### 5. No quotas

No minimum number of tests per change, no coverage percentage target and no tests-per-file count. A change that adds zero tests and cites existing ones is as good as one that adds tests. A reviewer never asks for "more tests" without naming the failure that is not caught.

### 6. Review runtime and flakes when adding tests

When a change adds or changes tests:

- **Runtime.** Run the suite before and after, and note the difference in the ticket or PR when the runner prints a time. A new test that is much slower than the tests around it says why (a real browser, a real subprocess) or is made faster.
- **Flakes.** Run each new test more than once. A test that depends on the clock, random values, network, test order or shared files is fixed before merge: fixed time, seeded values, local fakes, its own temp directory.
- **An existing flaky test** is never retried until green and never deleted quietly. Fix it, or remove it under rule 4 with its failure still covered, and say which on the ticket.

How many repeat runs, and what counts as "much slower", are not set here (see [Open questions](#open-questions)).

### 7. A temporary ceiling has an exit

A repo may set a temporary ceiling on its suite, such as a test count or a suite runtime, while overlap is trimmed. Such a ceiling is not a quota (rule 5) and follows these rules:

- It is written down with the ticket that set it, the number, and its **exit**: the condition that removes it, such as the trim ticket being done or the suite being under the number for the stated time.
- It never blocks a test that catches a distinct failure (rule 1) and never justifies cutting unique contract, security or regression coverage (rule 4). A new test that would break the ceiling ships, and the overage goes on the trim ticket.
- When the exit condition is met, the ceiling and its check are removed in the same change, and the ticket says so. A ceiling with no exit is removed.

One ceiling exists in kegclaude today and does not follow this rule: `slopkit/tests/test_conventions.py` caps `conventions.md` at 66 lines and 3,889 bytes, the file has been over it since before 2026-12-18, and the cap names no exit. Kevin's decision on that cap is already an open question in [no-comments-rule.md](no-comments-rule.md#open-questions) and [no-as-casts-exhaustive-switch.md](no-as-casts-exhaustive-switch.md). This doc adds a few more bytes to that file.

## When the rules apply

### First-code trigger

A repo that holds only notes or docs (like most of this one) has no tests to judge. The rules start to apply with the **first commit that adds code a test could run against**: a script, a hook, a library, an app. That commit:

- copies the base Code Review Rules (which carry these rules for reviewers) into the repo's `AGENTS.md`, per [code-review-rules-base.md](code-review-rules-base.md), and
- states its test choice under rule 2 like any other change.

### Reactivation triggers

A repo that has gone quiet, or a check that was put aside, is brought back under the rules when any of these happens:

- the first code change after the repo has been inactive: re-read the suite for flaky tests (rule 6) before trusting a green run;
- a temporary ceiling's exit condition is met, or the ceiling is broken (rule 7);
- a test is seen to flake (rule 6);
- a bug reaches a release that a test should have caught: the fix adds a regression test named after the bug, and the review asks why the existing coverage missed it.

## Examples

### Safe red/green example

Illustrative only: the bug, the file name and the test name below are made up to show the steps.

1. **Failure named.** "`proof` reports 0 failed when pytest's last line is `1 error in 0.20s`, because the parser only counts `failed`."
2. **Existing coverage checked.** The repo's tests for the count parser have no case with an `error` count. No existing test would fail. A new test is justified.
3. **Test added** as one more row in the parser's table-driven test (conventions.md: table-driven when only inputs differ), in `tests/test_counts.py`.
4. **Red/green recorded**, from the repo root, with the fix and the new row committed:

   ```
   python3 tools/slopkit/slop.py proof --ticket EXAMPLE-1 \
     --red-green HEAD~1 \
     --red-green-command "python3 -m unittest tests.test_counts" \
     --red-green-keep tests/test_counts.py \
     --ui "n/a: no UI" --live "n/a: no deploy" --not-verified nothing
   ```

   `--red-green-keep` carries the new test file into the parent checkout so the old code runs against the new test. The `red/green` line says `NOT PROVEN` unless the command failed at the parent and passes now. The author opens the saved red output and confirms the failure is the new row's assertion, not an import error.

Why this is safe: the red run happens in a temporary git worktree of the parent commit that slopkit removes afterwards ([slopkit/sloplib/redgreen.py](../slopkit/sloplib/redgreen.py)), the command is a local unit test with no network, secrets or live system, and nothing is pushed or deployed.

### Unnecessary test correctly rejected

Illustrative only.

- **Proposed:** a second test, `test_parses_two_failed`, next to an existing table row that already parses `3 passed, 1 failed`.
- **Author's check (rule 2):** the new test fails only when the `failed` count is misread, which the existing row already catches. It names no distinct failure.
- **Outcome:** the author drops the test and writes "Cited existing test: the `3 passed, 1 failed` row in the parser test." If the author had kept it, the reviewer flags it under Must fix, citing that row, and the author deletes it. No quota asks for it back.

Contrast: if the proposed test were the only one that checks that a secret is not printed in the proof output, rule 4 applies, and it stays even if it looks like overlap.

## Where these rules live

| Reader | Supported path | State |
|---|---|---|
| **Claude Code**, every session | `conventions.md`, imported by the global `CLAUDE.md` (see the README) | The `Tests` line points here |
| **Codex and other reviewers** in a repo | The repo's `AGENTS.md` `## Code Review Rules` section, copied from [code-review-rules-base.md](code-review-rules-base.md) | The base's Blockers and Must fix lines carry rules 2 and 4 and the rejected-test case. Repos that already copied the base update their own `AGENTS.md` on a per-repo ticket |
| **Future repos** | The base section, copied when the repo is created | No new-project scaffold exists yet (see [code-review-rules-base.md](code-review-rules-base.md#new-project-scaffold)); until one does, the first-code trigger above does the copy |

### Vendored tooling

slopkit is owned in kegclaude and copied into each repo as `tools/slopkit/` by `sync.py`, never edited by hand ([slopkit/README.md](../slopkit/README.md)). These rules change no kit code and add nothing to a repo's `tools/slopkit/`. Any check that enforces them, such as a proof line for the rule 2 outcome, is built in kegclaude's `slopkit/` source with its own tests and reaches repos through `sync.py`. Tests for other vendored code are fixed where that code comes from, not in the copy.

## Open questions

1. **Reading of the ticket's terms.** "Temporary ceiling exit", "runtime and flake review", "first-code trigger" and "reactivation trigger" are read here as rules 6 and 7 and the triggers above. The source doc is not in this repository. If it defines them differently, this doc changes to match.
2. **Numbers.** How many repeat runs make a flake check, what runtime growth needs a note, and how long a suite must stay under a ceiling before it exits. None is set here, on purpose, so none of them becomes a quota.
3. **Codex outside a repo.** Whether Codex reads a global instruction file, the way Claude Code reads `~/.claude/CLAUDE.md`, is not recorded in this repository. Until it is, Codex gets these rules only through each repo's `AGENTS.md`.
4. **A slopkit check for rule 2.** `slop.py proof` already records red/green. Whether it should also require a `tests` note of "new", "cited" or "no-test: reason" is a code change for a later ticket.
5. **The `conventions.md` size cap** (rule 7): raise it, give it an exit, or trim the file.

## Sources

- [conventions.md](../conventions.md): Judgment `Tests` line.
- [code-review-rules-base.md](code-review-rules-base.md): base review section.
- [review-finding-format.md](review-finding-format.md): a finding carries a command that reproduces it.
- [slopkit/README.md](../slopkit/README.md) and `slopkit/sloplib/proof.py`, `slopkit/sloplib/redgreen.py`, `slopkit/slop.py`: the `proof` command and its red/green options.
- `slopkit/tests/test_conventions.py`: the `conventions.md` size cap.
