# slopkit

One lint setup for every repo: Kevin's conventions as ESLint and ruff rules, a few checks of its own (SLOP001 to SLOP006, `keg/*`), and a ratchet that lets old findings stay but never grow. The source is this directory. Each repo carries a copy at `tools/slopkit/`, written by `sync.py` and never edited by hand.

## Commands

Run these from the repo root. Python 3.11 or newer, standard library only.

| Command | What it does |
|---|---|
| `python3 tools/slopkit/slop.py check` | Lints. Fails unless the findings equal `slop-baseline.json` exactly. Each finding prints a `DO INSTEAD` line. |
| `python3 tools/slopkit/slop.py check --base origin/main` | The same, and fails if the baseline, the lint config, `slop.config.json` rule settings or the kit copy are looser than on that ref. |
| `python3 tools/slopkit/slop.py fix` | Runs the ESLint and ruff autofixes, lowers the baseline to match, then checks. |
| `python3 tools/slopkit/slop.py baseline --tighten` | Lowers baseline counts after you fixed findings. It never raises one. |
| `python3 tools/slopkit/slop.py report --by-rule` | Totals per rule, for cleanup tickets. |
| `python3 tools/slopkit/slop.py self-check` | Verifies the copy against `tools/slopkit/MANIFEST.json`. |
| `python3 tools/slopkit/slop.py proof --ticket ID ...` | Runs check and the repo's tests and prints the `## Proof` block for a ticket. |
| `python3 tools/slopkit/slop.py guards` | For each guard in `guards.json`: removes it in a copy of the repo and fails unless its named test fails. See "Guard register". |

There are no inline suppressions. `eslint-disable`, `noqa` and `type: ignore` comments are ignored by the run and reported as findings.

## Adopt the kit in a repo

Work on a branch of the repo. Steps 1 to 6 were followed as written on copies of bullpen, workbench and vivisualizer.

1. **Copy the kit in.** From kegclaude:

   ```
   python3 slopkit/sync.py sync ~/code/<repo> --ts --py
   ```

   Pass only the flag for a language the repo has. Sync creates `slop.config.json`, `eslint.config.js` and `ruff.toml` when they do not exist, and never overwrites one. Read what it prints: a line that starts with `kept`, says a file `does not use the kit`, or names `pyproject.toml` means the repo already has lint config and step 3 applies.

2. **Install the tools.** The pinned versions are in `tools/slopkit/versions.json`.

   - TypeScript repos: `npm install --save-dev --save-exact eslint@10.16.0 typescript-eslint@8.75.0 eslint-plugin-import-x@4.19.0 eslint-import-resolver-typescript@4.4.6`. TypeScript itself must be 5.4 or newer and below 6.1.
   - Python repos: ruff 0.15.8 on PATH (`pip install ruff==0.15.8`), or `uv`, which runs the pinned version for you. Ruff is a dev tool only; it is not a runtime dependency.

3. **Keep one lint setup.** A repo that already lints has to hand over to the kit, or every finding is counted by two ratchets.

   - ESLint reads one config file. Make `eslint.config.js` the template from `slopkit/templates/eslint.config.js` and delete any other `eslint.config.*`. A rule the repo needs and the kit does not have goes in a block after `kegConfig(...)` in that file.
   - Ruff reads `ruff.toml` before `pyproject.toml`. Move the `[tool.ruff]` settings the repo still needs into `ruff.toml`, below the `extend` line, and delete that section.
   - Remove the repo's own lint script and baseline from `npm test` and CI once `slop.py check` is there. A check the kit cannot express (for example an import rule written in Python) stays, as its own script.
   - One config per tool, at the repo root. `check --base` rejects a nested `eslint.config.*` or `ruff.toml`.

4. **Fill in `slop.config.json`.**

   | Key | Value |
   |---|---|
   | `ticket_prefixes` | The Workbench prefixes a comment may cite, for example `["BULLPEN"]`. |
   | `ts.paths`, `py.paths` | Every directory with source or tests. A directory left out is not linted. |
   | `ts.react` | `true` when the repo has React components. |
   | `timers` | `allow`: the files that own scheduling and retry. `use_instead`: what other code should call. |
   | `layers`, `unassigned_files` | Import boundaries, when the repo has layers. Leave `[]` and `"off"` otherwise. |
   | `restricted_apis` | Calls that must go through one module, each with `use_instead`. |
   | `proof.tests` | The test commands `slop.py proof` runs. |

5. **Make TypeScript ready.** `tsconfig.json` needs `"strict": true` (SLOP010). Every linted `.ts` file must be included by the nearest `tsconfig.json` above it; a file that is not gets one `eslint/parse-error` finding and no other check. If tests are excluded from that tsconfig, include them (with `noEmit`) or leave their directory out of `ts.paths`.

6. **Record the baseline.**

   ```
   python3 tools/slopkit/slop.py fix          # optional: apply the safe autofixes first
   python3 tools/slopkit/slop.py baseline --init
   python3 tools/slopkit/slop.py report --by-rule
   python3 tools/slopkit/slop.py check        # must print PASS
   ```

   Commit `tools/slopkit/`, `slop.config.json`, the lint config and `slop-baseline.json` together. Post the per-rule totals on the repo's slop-proof parent ticket, so cleanup tickets can be filed per rule.

7. **Run it where changes are checked.** Add `python3 tools/slopkit/slop.py check` to `npm test` (or the repo's test command), and the two steps from `slopkit/templates/ci-step.yml` to CI: `self-check`, then `check --base origin/main`.

8. **List the repo** in `slopkit/repos.json`, so `python3 slopkit/sync.py drift --all` reports it when its copy falls behind.

## Day to day

- A new finding fails `check`. Fix the code as the `DO INSTEAD` line says. Do not raise the baseline: `check --base` fails when a count goes up.
- After fixing old findings, run `baseline --tighten` and commit the lower counts. `check` also fails when findings are below the baseline, so the baseline cannot go stale.
- A change to the kit copy, to the lint config or to the rule settings in `slop.config.json` fails `check --base` on purpose. Kevin merges those by hand.

## Guard register

A safety check can be deleted, or its test skipped, and every test still passes. `guards.json` at the repo root lists the checks that must not go quiet, and `slop.py guards` proves each one is still tested.

```json
{
  "leave_out": ["dist"],
  "guards": [
    {
      "id": "refuse-negative-payment",
      "file": "src/pay.py",
      "find": "    if amount < 0:\n        raise ValueError('negative amount')\n",
      "replace": "",
      "command": "python3 -m unittest discover -v -s tests",
      "test": "test_pay.PayTest.test_refuses_a_negative_amount"
    },
    {
      "id": "login-contract",
      "command": "python3 -m unittest discover -v -s tests",
      "test": "test_login.LoginTest.test_refuses_a_wrong_password"
    }
  ]
}
```

For each entry the command copies the repo to a temporary folder (without `.git` and the `leave_out` paths), replaces `find` with `replace` in `file` there, and runs `command` in the copy. The working copy is never edited. It reports a problem when:

- `find` is not in `file` exactly once;
- `command` passes with the guard removed;
- `command` fails, but `test` is not among the failures;
- `test` was skipped, or expected to fail;
- `command` could not start or did not finish within `timeout_seconds` (default 1800).

An entry without `file`, `find` and `replace` only checks that `test` ran and was not skipped. `"replace": ""` deletes the text.

- `command` is split into words and run without a shell, so no pipes or `&&`. It must print one line per test: `unittest -v`, `pytest -v`, `node --test`, or the verbose reporter of vitest or jest.
- `test` must match a whole name in that output. Use the full id (`module.Class.test_name`, `file.py::test_name`) when two tests share a name.
- The entry's test should assert the reason for the refusal, not only a status code, or it can fail for another cause and still count.
- `--only ID` checks one guard. Exit code 0 is no problems, 1 is a problem, 2 is a register that cannot be read.
- Each guard costs one copy of the repo and one run of its command. Nothing runs this on a schedule.

## Upgrade the kit

Run `sync.py sync <repo>` again, then `slop.py check`. When the new kit adds a rule, run `baseline --add-rule RULE` for it; when it removes one, `baseline --drop-rule RULE`. Commit the copy and the baseline in one change that contains nothing else.

## Change the kit

- Rules: `eslint/convention-rules.js`, `eslint/rules/`, `ruff.toml`, `sloplib/pychecks.py`.
- Every enabled rule needs an entry in `guidance.json` that names the fix and never a way to hide the finding. `tests/test_guidance.py` enforces both.
- `../conventions.md` cites rule ids; `conventions-map.json` and `tests/test_conventions.py` keep them real.
- Bump `kit_version` in `versions.json` and `version` in `eslint/package.json` together.
- Tests: `npm ci` here once, then from the kegclaude root `python3 -m unittest discover -s slopkit/tests`.
