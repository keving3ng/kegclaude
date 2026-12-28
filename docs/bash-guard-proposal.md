# Proposal: a parsed, tested guard for destructive Bash commands

AGENTCONFIG-12, 2026-12-18. This proposal is for Kevin's review. Nothing in `~/.claude/` or any live hook was changed. The guard script and its tests are in the diff below. The diff is not committed, because this run may change documentation only.

Re-checked 2026-12-19 on current `main`: the diff below still applies with `git apply --check`, and `python3 -m unittest hooks/tests/test_bash_guard.py` ran 10 tests, OK (Python 3.11.2). The check ran in a throwaway copy; nothing was committed except this note. Still not done: committing the two files, pointing `~/.claude/settings.json` at the script (Kevin's step) and updating the README once it is installed.

## Why

The PreToolUse (Bash) hook in `~/.claude/settings.json` is one jq and grep line over the whole command text:

```text
grep -qiE '(rm -rf|git push.*--force|drop table|reset --hard|git clean -f|git branch -[Dd])'
```

Two defects were observed:

1. **False positive.** During the 2026-12-09 audit it denied a read-only `rg`, because the search pattern contained `git branch -d`.
2. **Conflict with a standing permission.** The memory note `feedback_worktree_cleanup.md` says to remove finished worktrees with `git branch -d` (never `-D`). The hook denies `-d` too.

It also misses `git stash` (the stash is shared by every worktree), `git checkout -- .`, `git restore .` and force pushes written as `-f` or `+main`.

## What the guard does

`hooks/bash_guard.py` is a PreToolUse hook for Bash, standard library only. It checks each command's argv, not its raw text:

- It splits the command with `shlex` on `;`, `&&`, `||`, `|`, `&`, parentheses and newlines, and drops redirections.
- It skips `sudo`, `env`, `command`, `exec`, `nohup`, `time`, `nice`, `timeout` and `VAR=value` prefixes, and `git` global options such as `-C DIR` and `-c key=value`.
- It checks again the command inside `sh -c` / `bash -c`, `eval`, `ssh HOST ...`, `find ... -exec`, `xargs rm`, `$(...)` and backticks (outside single quotes, where the shell runs them), and a heredoc body when the heredoc feeds a shell or `ssh`.
- A heredoc that feeds anything else (for example `cat <<EOF > notes.md`) is text, so its body is not checked.
- If the command cannot be parsed (for example an unclosed quote), the guard falls back to the current regex, so such a command is denied exactly as it is today.

A refusal is a PreToolUse `permissionDecision: "deny"`. The reason starts with `Refused:`, names what was blocked, gives the command to use instead, and ends by saying to ask Kevin. A test checks every denied row for both.

| Rule | Denied | Allowed | What the refusal says to do |
|---|---|---|---|
| `rm -rf` | `-r`/`-R`/`--recursive` together with `-f`/`--force` (any order, joined or apart) on a path outside `/tmp`, `/private/tmp` or `$TMPDIR`. Also `/tmp` itself, `..` that leaves it, `~`, `$VAR`, `xargs rm -rf` and `find -exec rm -rf {}` | `rm -rf /tmp/build-42`. A directory set by `env -C` or `sudo -D`, the `find` start paths behind `{}` (also after escaped `\;` and `\( \)`), and a heredoc sent to `ssh` (directory unknown) are checked too. A relative path is resolved against the `cwd` in the hook payload and against every `cd`/`pushd` destination earlier in the command; all of them must be inside those folders, and a destination the guard cannot read (`cd $X`, `cd ~`, `cd -`) denies it. `rm -r` without `-f` stays allowed, as today | Delete named files with `rm FILE`, or remove a finished worktree with `git worktree remove PATH`; if it is really needed, ask Kevin |
| Force push | `--force`, `-f` (also inside `-uf`), `+refspec` | | Push normally; on your own non-default branch use `git push --force-with-lease origin BRANCH`; never rewrite main or master, ask Kevin |
| `--force-with-lease` | No branch named, or the destination is `main`, `master` or `HEAD` | `git push --force-with-lease origin feature-x`, also `HEAD:feature-x` | Name a non-default branch; main and master are never force-pushed, ask Kevin |
| `git reset --hard` | Always | `--soft`, `--mixed`, `--keep` | Commit a WIP first, or move the branch with `git reset --keep REF`, which refuses to drop changes; ask Kevin |
| `git clean` | `-f`/`--force`, also inside `-fdx` | `git clean -n` | Run `git clean -n` to list the files and remove named files; ask Kevin |
| `git branch` | `-D`, or `-d`/`--delete` with `-f`/`--force` | `git branch -d`, `--delete` | "Use `git branch -d` (merged only); if it refuses, ask Kevin." |
| `git stash` | Bare `git stash`, `git stash -u`, `push` without `-m`, `save` without a message, `pop`, `drop` without a named entry, `clear` | `list`, `show`, `apply SHA`, `push -u -m UNIQUE-TAG` | Use a WIP commit, or `git stash push -u -m UNIQUE-TAG`, then `git stash apply SHA` and drop your entry by its tag; ask Kevin |
| Whole-tree discard | `git checkout` or `git restore` with pathspec `.`, `./`, `:/`, `*` or `:(top)`, for example `git checkout -- .`, `git checkout HEAD -- .`, `git restore .`; `git restore --pathspec-from-file` | `git checkout -- FILE`, `git restore FILE`, `git restore --staged .` (only unstages) | Restore named files with `git restore PATH`, or commit a WIP first; ask Kevin |
| `git worktree remove` | `--force`/`-f` | Without `--force` | Use `git worktree remove PATH`; if it refuses, ask Kevin |
| `DROP TABLE` | The text `DROP TABLE` (any case) anywhere in a command that runs `psql`, `sqlite3`, `sqlite`, `mysql` or `mariadb`: as `-c`, as an argument, piped in, in a heredoc or through `docker exec` | `rg 'drop table'`, a commit message | Ask Kevin to run it |

Allowed examples from the test table: `rg -n 'git branch -d' docs/` (the audit false positive), `git commit -m 'guard: deny git push --force and rm -rf'`, `cat <<'EOF' > notes.md` with `git reset --hard` in the body, and a `git commit -m "$(cat <<'EOF' ...)"` message that mentions `git branch -D`.

## Compared with the current hook

**Still denied.** Every pattern the current regex denies is still denied in its command form: `rm -rf` (outside `/tmp`), `git push ... --force`, `drop table` sent to a database client, `reset --hard`, `git clean -f` and `git branch -D`. A test checks that the table has at least one denied row for each of the six patterns.

**Allowed now, as the ticket asks.** Kevin should confirm these, because each one loosens the current hook:

- `git branch -d` (merged only).
- `rm -rf` on a path under `/tmp`, `/private/tmp` or `$TMPDIR`.
- `git push --force-with-lease` to a named branch other than main and master. Today the regex `git push.*--force` denies it too.
- `DROP TABLE` text in a command that runs no database client, for example `python3 -c "...DROP TABLE..."` or a file written by `cat`. The ticket scopes the rule to psql and sqlite arguments; today any command containing the text is denied.
- The pattern text inside a quoted argument or a heredoc body (`rg`, `grep`, commit messages, notes).

**Denied now, new.** `rm -fr` and `rm -r -f`, `git clean -df`, force pushes written as `-f` or `+main`, the `git stash` forms, whole-tree checkout and restore, and `git worktree remove --force`. `git stash drop` without a named entry and `git stash clear` are not in the ticket; they are added because they delete stash entries other sessions may own. Kevin to decide whether to keep them.

## Tests

`hooks/tests/test_bash_guard.py` uses `unittest` and the standard library only, like `hooks/tests/test_lint_on_write.py`. It loads the hook by file path. It has:

- A table of 69 commands, each with the rule it should hit or none: 24 allowed, 45 denied. The table test checks the exact set of rules each command hits.
- `test_table_is_large_enough`: at least 30 rows.
- `test_every_legacy_pattern_still_denied`: each of the six current patterns has a denied row.
- `test_every_denial_says_what_to_do`: every denied row's reason starts with `Refused:` and says to ask Kevin.
- `test_branch_capital_d_names_the_merged_only_command`: the `-D` refusal says "`git branch -d` (merged only); if it refuses, ask Kevin".
- `AuditFalsePositiveRegressionTest`: `rg -n 'git branch -d' docs/` matches the current regex and is allowed by the new guard.
- Hook protocol tests that run the script as a subprocess: the deny JSON for `git branch -D x`, no output for `git branch -d x`, a relative `rm -rf build` allowed when the payload `cwd` is under `/tmp`, and no output for a payload that is not JSON.

Result in this run (Python 3.11.2, Linux): `python3 -m unittest hooks/tests/test_bash_guard.py`, 10 tests, OK. I removed the two files, applied the diff with `git apply` to the clean checkout and ran the tests again: OK. `python3 -m unittest discover -s hooks/tests` also passes (17 tests, 6 skipped because `shellcheck` is not installed here). `ruff` is not installed in this container, so the files were not linted; they hold no comments or docstrings, per `conventions.md`.

**Not verified here:** the guard has not run as a live Claude Code hook. The subprocess test feeds it the payload shape the hook receives (`tool_input.command`, `cwd`), but the real install was not exercised.

## Limits and open questions

- **Scratchpad path.** The ticket allows `rm -rf` in "the scratchpad/tmp". This repository does not record the scratchpad's path, so the guard allows only `/tmp`, `/private/tmp` and `$TMPDIR` as the hook process sees it. Kevin to name the scratchpad path if it is elsewhere.
- **Variables are not expanded.** `rm -rf "$TMPDIR/x"` is denied, because the guard cannot see the value. Agents must write the path out.
- **Default branch.** main and master are treated as default; the guard does not read `origin/HEAD`. `--force-with-lease` with no branch or `HEAD` is denied, because the current branch is unknown to the hook.
- **Not covered:** `find -delete`, `git push --delete` and `git push origin :branch`, `git branch -M`, `git checkout -f`, `git switch --discard-changes`, `DROP DATABASE`, `TRUNCATE`, SQL run from a file (`psql -f`) or from another language. The current hook does not cover them either, except `DROP TABLE` text in another language (see above).
- **Backticks.** Backticks and `$(...)` inside double quotes are checked, because bash runs them. Inside single quotes they are text and are not checked.
- **Relation to the container env guard** ([container-env-guard-proposal.md](container-env-guard-proposal.md)): the two are separate hooks. Both expose `check(command)`, so they can be merged into one later.

## Install (Kevin)

1. Apply the diff below from the repository root, for example by copying the block into `guard.diff` and running `git apply guard.diff`. Then run `python3 -m unittest hooks/tests/test_bash_guard.py`.
2. In `~/.claude/settings.json`, replace the command of the PreToolUse `Bash` hook that runs the jq and grep guard with:

   ```json
   { "type": "command", "command": "python3 /Users/kevingeng/code/kegclaude/hooks/bash_guard.py" }
   ```

   Keep the second `Bash` hook, the audit log to `~/.claude/bash-history.log`.
3. Regenerate the README environment block with `python3 scripts/render_env_reference.py`, as the README says, and update the PreToolUse (Bash) guard bullet in the README to say the parsed guard is installed.

## The diff

```diff
diff --git a/hooks/bash_guard.py b/hooks/bash_guard.py
new file mode 100644
index 0000000..03c1278
--- /dev/null
+++ b/hooks/bash_guard.py
@@ -0,0 +1,460 @@
+#!/usr/bin/env python3
+from __future__ import annotations
+
+import json
+import os
+import posixpath
+import re
+import shlex
+import sys
+from dataclasses import dataclass
+
+LEGACY_PATTERN = re.compile(r"(rm -rf|git push.*--force|drop table|reset --hard|git clean -f|git branch -[Dd])", re.IGNORECASE)
+DROP_TABLE = re.compile(r"\bdrop\s+table\b", re.IGNORECASE)
+ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
+HEREDOC = re.compile(r"(?<!<)<<(?!<)-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
+
+SEPARATORS = frozenset({";", "&&", "||", "|", "&", "|&", ";;", "(", ")", "{", "}"})
+REDIRECTS = frozenset({">", ">>", "<", "<<", "<<<", ">&", "<&", "&>", "&>>", ">|"})
+SHELLS = frozenset({"sh", "bash", "zsh", "dash", "ash", "ksh"})
+DB_CLIENTS = frozenset({"psql", "sqlite3", "sqlite", "mysql", "mariadb"})
+DEFAULT_BRANCHES = frozenset({"main", "master"})
+WHOLE_TREE = frozenset({".", "./", ":/", ":/.", "*", ":(top)", ":(top)."})
+TMP_ROOTS = ("/tmp", "/private/tmp")
+
+PREFIX_VALUE_OPTS = {
+    "sudo": frozenset({"-u", "-g", "-h", "-C", "-D", "-p", "-r", "-t", "-U", "-T"}),
+    "env": frozenset({"-u", "--unset", "-C", "--chdir", "-S", "--split-string"}),
+    "nice": frozenset({"-n", "--adjustment"}),
+    "timeout": frozenset({"-s", "--signal", "-k", "--kill-after"}),
+    "command": frozenset(),
+    "exec": frozenset({"-a"}),
+    "nohup": frozenset(),
+    "time": frozenset({"-f", "--format", "-o", "--output"}),
+    "xargs": frozenset({"-I", "-L", "-n", "-P", "-s", "-d", "-E", "-a", "--arg-file", "--delimiter", "--max-args", "--max-procs"}),
+}
+GIT_GLOBAL_VALUE_OPTS = frozenset({"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env"})
+PUSH_VALUE_OPTS = frozenset({"-o", "--push-option", "--repo", "--receive-pack", "--exec"})
+SSH_VALUE_OPTS = frozenset("BbcDEeFIiJLlmOoPpQRSWw")
+
+ASK = "if it is really needed, ask Kevin to run it"
+
+
+@dataclass(frozen=True)
+class Denial:
+    rule: str
+    reason: str
+
+
+def tokenize(command: str) -> list[str]:
+    lexer = shlex.shlex(command.replace("\n", " ; "), posix=True, punctuation_chars=";&|()<>")
+    lexer.whitespace_split = True
+    return list(lexer)
+
+
+def segments(tokens: list[str]) -> list[list[str]]:
+    out: list[list[str]] = [[]]
+    skip_next = False
+    for token in tokens:
+        if skip_next:
+            skip_next = False
+        elif token in SEPARATORS:
+            out.append([])
+        elif token in REDIRECTS:
+            if out[-1] and out[-1][-1].isdigit():
+                out[-1].pop()
+            skip_next = True
+        else:
+            out[-1].append(token)
+    return [seg for seg in out if seg]
+
+
+def basename(word: str) -> str:
+    return word.rsplit("/", 1)[-1]
+
+
+def short_flags(word: str) -> str:
+    return word[1:] if word.startswith("-") and not word.startswith("--") and len(word) > 1 else ""
+
+
+def split_heredocs(command: str) -> tuple[str, list[tuple[str, str]]]:
+    lines = command.split("\n")
+    kept: list[str] = []
+    bodies: list[tuple[str, str]] = []
+    i = 0
+    while i < len(lines):
+        line = lines[i]
+        kept.append(line)
+        i += 1
+        for match in HEREDOC.finditer(line):
+            delimiter = match.group(2)
+            body: list[str] = []
+            while i < len(lines) and lines[i].strip() != delimiter:
+                body.append(lines[i])
+                i += 1
+            i += 1
+            bodies.append((line, "\n".join(body)))
+    return "\n".join(kept), bodies
+
+
+def substitutions(command: str) -> list[str]:
+    found: list[str] = []
+    in_single = in_double = False
+    i = 0
+    while i < len(command):
+        char = command[i]
+        if char == "\\" and not in_single:
+            i += 2
+            continue
+        if char == "'" and not in_double:
+            in_single = not in_single
+        elif char == '"' and not in_single:
+            in_double = not in_double
+        elif not in_single and char == "`":
+            end = command.find("`", i + 1)
+            end = len(command) if end == -1 else end
+            found.append(command[i + 1 : end])
+            i = end
+        elif not in_single and command.startswith("$(", i):
+            depth, j = 1, i + 2
+            while j < len(command) and depth:
+                depth += {"(": 1, ")": -1}.get(command[j], 0)
+                j += 1
+            found.append(command[i + 2 : j - 1])
+            i = j - 1
+        i += 1
+    return found
+
+
+def strip_prefixes(argv: list[str]) -> list[str]:
+    while argv:
+        head = basename(argv[0])
+        if ASSIGNMENT.match(argv[0]):
+            argv = argv[1:]
+        elif head in PREFIX_VALUE_OPTS:
+            value_opts = PREFIX_VALUE_OPTS[head]
+            argv = argv[1:]
+            while argv and argv[0].startswith("-") and argv[0] != "-":
+                argv = argv[2:] if argv[0] in value_opts else argv[1:]
+            if head == "timeout" and argv:
+                argv = argv[1:]
+            if head == "xargs" and argv and basename(argv[0]) == "rm":
+                return [*argv, "$XARGS"]
+        else:
+            break
+    return argv
+
+
+def split_options(args: list[str], value_opts: frozenset[str]) -> tuple[list[str], list[str]]:
+    opts: list[str] = []
+    i = 0
+    while i < len(args) and args[i].startswith("-") and args[i] != "-":
+        if args[i] == "--":
+            return opts, args[i + 1 :]
+        opts.append(args[i])
+        if args[i] in value_opts:
+            i += 1
+        i += 1
+    return opts, args[i:]
+
+
+def under_tmp(path: str, cwd: str | None) -> bool:
+    if "$" in path or path.startswith("~") or path.startswith("-"):
+        return False
+    if not path.startswith("/"):
+        if not cwd:
+            return False
+        path = posixpath.join(cwd, path)
+    normal = posixpath.normpath(path)
+    roots = [*TMP_ROOTS, os.environ.get("TMPDIR", "").rstrip("/")]
+    return any(root and normal.startswith(root + "/") for root in roots)
+
+
+def check_rm(args: list[str], cwd: str | None) -> list[Denial]:
+    recursive = force = False
+    targets: list[str] = []
+    options_done = False
+    for word in args:
+        if not options_done and word == "--":
+            options_done = True
+        elif not options_done and word.startswith("--"):
+            recursive = recursive or word == "--recursive"
+            force = force or word == "--force"
+        elif not options_done and short_flags(word):
+            recursive = recursive or bool(set(short_flags(word)) & {"r", "R"})
+            force = force or "f" in short_flags(word)
+        else:
+            targets.append(word)
+    if not (recursive and force) or not targets:
+        return []
+    outside = [t for t in targets if not under_tmp(t, cwd)]
+    if not outside:
+        return []
+    shown = "the paths from xargs" if outside == ["$XARGS"] else " ".join(t for t in outside if t != "$XARGS")
+    return [
+        Denial(
+            "rm -rf",
+            f"Refused: `rm -rf` on {shown}, which is outside /tmp. Delete named files with `rm FILE`, "
+            f"or remove a finished worktree with `git worktree remove PATH`; {ASK}.",
+        )
+    ]
+
+
+def push_destinations(words: list[str]) -> list[str]:
+    refspecs = words[1:]
+    return [spec.lstrip("+").split(":")[-1].removeprefix("refs/heads/") for spec in refspecs]
+
+
+def check_push(args: list[str]) -> list[Denial]:
+    lease = force = False
+    words: list[str] = []
+    skip_next = False
+    for word in args:
+        if skip_next:
+            skip_next = False
+        elif word.startswith("--force-with-lease") or word == "--force-if-includes":
+            lease = True
+        elif word == "--force" or "f" in short_flags(word):
+            force = True
+        elif word in PUSH_VALUE_OPTS:
+            skip_next = True
+        elif not word.startswith("-"):
+            words.append(word)
+    force = force or any(word.startswith("+") for word in words[1:])
+    if force:
+        return [
+            Denial(
+                "push --force",
+                "Refused: force push. Push normally; on your own non-default branch use "
+                "`git push --force-with-lease origin BRANCH`; never rewrite main or master, ask Kevin.",
+            )
+        ]
+    if not lease:
+        return []
+    destinations = push_destinations(words)
+    if destinations and not any(d in DEFAULT_BRANCHES or d in {"HEAD", ""} for d in destinations):
+        return []
+    return [
+        Denial(
+            "push --force-with-lease",
+            "Refused: `--force-with-lease` needs an explicit non-default branch, for example "
+            "`git push --force-with-lease origin my-branch`; main and master are never force-pushed, ask Kevin.",
+        )
+    ]
+
+
+def whole_tree(paths: list[str]) -> bool:
+    return any(path.rstrip("/") in {"", "."} or path in WHOLE_TREE for path in paths)
+
+
+def check_checkout(args: list[str]) -> list[Denial]:
+    if "--" in args:
+        paths = args[args.index("--") + 1 :]
+    else:
+        paths = [word for word in args if not word.startswith("-") or word in WHOLE_TREE]
+    if whole_tree(paths):
+        return [discard_denial("git checkout")]
+    return []
+
+
+def check_restore(args: list[str]) -> list[Denial]:
+    staged = any(word in {"--staged", "-S"} or (short_flags(word) and "S" in short_flags(word)) for word in args)
+    worktree = any(word in {"--worktree", "-W"} or (short_flags(word) and "W" in short_flags(word)) for word in args)
+    if staged and not worktree:
+        return []
+    _, paths = split_options(args, frozenset({"-s", "--source", "--pathspec-from-file"}))
+    if whole_tree(paths) or "--pathspec-from-file" in " ".join(args):
+        return [discard_denial("git restore")]
+    return []
+
+
+def discard_denial(what: str) -> Denial:
+    return Denial(
+        "discard whole tree",
+        f"Refused: `{what}` of the whole tree discards every uncommitted change, other sessions' too. "
+        f"Restore named files with `git restore PATH`, or commit a WIP first; {ASK}.",
+    )
+
+
+def check_stash(args: list[str]) -> list[Denial]:
+    sub = args[0] if args and not args[0].startswith("-") else "push"
+    rest = args[1:] if args and not args[0].startswith("-") else args
+    stash_help = (
+        "The stash is shared by every worktree and session. Use a WIP commit, or "
+        "`git stash push -u -m UNIQUE-TAG`, then `git stash apply SHA` and drop your entry by its tag; if neither fits, ask Kevin."
+    )
+    has_message = any(w in {"-m", "--message"} or w.startswith("--message=") or (short_flags(w).endswith("m")) for w in rest)
+    if sub in {"push", "save"} and (has_message or sub == "save" and rest):
+        return []
+    if sub in {"push", "save"}:
+        return [Denial("git stash", f"Refused: `git stash` without a unique message. {stash_help}")]
+    if sub == "pop":
+        return [Denial("git stash pop", f"Refused: `git stash pop` can take another session's entry. {stash_help}")]
+    if sub == "clear" or (sub == "drop" and not [w for w in rest if not w.startswith("-")]):
+        return [Denial("git stash drop", f"Refused: `git stash {sub}` without a named entry can delete another session's work. {stash_help}")]
+    return []
+
+
+def check_branch(args: list[str]) -> list[Denial]:
+    flags = "".join(short_flags(word) for word in args)
+    delete = "d" in flags or "D" in flags or "--delete" in args
+    forced = "D" in flags or (delete and ("f" in flags or "--force" in args))
+    if forced:
+        return [Denial("git branch -D", "Refused: `git branch -D`. Use `git branch -d` (merged only); if it refuses, ask Kevin.")]
+    return []
+
+
+def check_git(args: list[str]) -> list[Denial]:
+    _, words = split_options(args, GIT_GLOBAL_VALUE_OPTS)
+    if not words:
+        return []
+    sub, rest = words[0], words[1:]
+    if sub == "push":
+        return check_push(rest)
+    if sub == "reset" and "--hard" in rest:
+        return [
+            Denial(
+                "reset --hard",
+                "Refused: `git reset --hard` discards uncommitted work. Commit a WIP first, or move the branch with "
+                f"`git reset --keep REF`, which refuses to drop changes; {ASK}.",
+            )
+        ]
+    if sub == "clean" and any(word == "--force" or "f" in short_flags(word) for word in rest):
+        return [
+            Denial(
+                "clean -f",
+                f"Refused: `git clean -f` deletes untracked files for good. Run `git clean -n` to list them and remove named files; {ASK}.",
+            )
+        ]
+    if sub == "branch":
+        return check_branch(rest)
+    if sub == "stash":
+        return check_stash(rest)
+    if sub == "checkout":
+        return check_checkout(rest)
+    if sub == "restore":
+        return check_restore(rest)
+    if sub == "worktree" and rest[:1] == ["remove"] and any(w == "--force" or "f" in short_flags(w) for w in rest[1:]):
+        return [
+            Denial(
+                "worktree remove --force",
+                "Refused: `git worktree remove --force` deletes uncommitted work. Use `git worktree remove PATH`; if it refuses, ask Kevin.",
+            )
+        ]
+    return []
+
+
+def ssh_remote(args: list[str]) -> str | None:
+    i = 0
+    while i < len(args) and args[i].startswith("-"):
+        if len(args[i]) == 2 and args[i][1] in SSH_VALUE_OPTS:
+            i += 1
+        i += 1
+    return " ".join(args[i + 1 :]) if i + 1 < len(args) else None
+
+
+def check_find_exec(args: list[str], cwd: str | None) -> list[Denial]:
+    denials: list[Denial] = []
+    for i, word in enumerate(args):
+        if word in {"-exec", "-execdir", "-ok", "-okdir"}:
+            inner = []
+            for part in args[i + 1 :]:
+                if part in {";", "+"}:
+                    break
+                inner.append(part)
+            denials += check_argv(inner, cwd)[0]
+    return denials
+
+
+def check_argv(argv: list[str], cwd: str | None) -> tuple[list[Denial], bool]:
+    argv = strip_prefixes(argv)
+    if not argv:
+        return [], False
+    head, rest = basename(argv[0]), argv[1:]
+    uses_db = any(basename(word) in DB_CLIENTS for word in argv)
+    if head == "git":
+        return check_git(rest), uses_db
+    if head == "rm":
+        return check_rm(rest, cwd), uses_db
+    if head == "find":
+        return check_find_exec(rest, cwd), uses_db
+    if head == "eval":
+        return check_command(" ".join(rest), cwd)
+    if head in SHELLS:
+        opts, words = split_options(rest, frozenset({"-o", "-O"}))
+        if any("c" in short_flags(o) for o in opts) and words:
+            return check_command(words[0], cwd)
+        return [], uses_db
+    if head == "ssh":
+        remote = ssh_remote(rest)
+        return check_command(remote, None) if remote else ([], uses_db)
+    return [], uses_db
+
+
+def heads(line: str) -> set[str]:
+    try:
+        argvs = [strip_prefixes(seg) for seg in segments(tokenize(line))]
+    except ValueError:
+        return set(SHELLS)
+    return {basename(argv[0]) for argv in argvs if argv}
+
+
+def check_command(command: str, cwd: str | None) -> tuple[list[Denial], bool]:
+    text, bodies = split_heredocs(command)
+    denials: list[Denial] = []
+    uses_db = False
+    try:
+        tokens = tokenize(text)
+    except ValueError:
+        match = LEGACY_PATTERN.search(command)
+        if match:
+            denials.append(
+                Denial(
+                    "unparsed",
+                    f"Refused: the command could not be parsed and contains `{match.group(0)}`. "
+                    f"Fix the quoting and run it again; {ASK}.",
+                )
+            )
+        return denials, False
+    for inner in substitutions(text):
+        found, db = check_command(inner, cwd)
+        denials += found
+        uses_db = uses_db or db
+    for argv in segments(tokens):
+        found, db = check_argv(argv, cwd)
+        denials += found
+        uses_db = uses_db or db
+    for intro, body in bodies:
+        if heads(intro) & (SHELLS | {"ssh"}):
+            found, db = check_command(body, cwd)
+            denials += found
+            uses_db = uses_db or db
+    return denials, uses_db
+
+
+def check(command: str, cwd: str | None = None) -> list[Denial]:
+    denials, uses_db = check_command(command, cwd)
+    if uses_db and DROP_TABLE.search(command):
+        denials.append(Denial("drop table", "Refused: `DROP TABLE` sent to a database client. If the table really must go, ask Kevin to run it."))
+    return denials
+
+
+def main() -> int:
+    try:
+        payload = json.load(sys.stdin)
+        command = payload["tool_input"]["command"]
+    except (ValueError, KeyError, TypeError):
+        return 0
+    if not isinstance(command, str):
+        return 0
+    cwd = payload.get("cwd") if isinstance(payload.get("cwd"), str) else None
+    denials = check(command, cwd)
+    if denials:
+        reason = " ".join(dict.fromkeys(d.reason for d in denials))
+        decision = {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}
+        print(json.dumps({"hookSpecificOutput": decision}))
+    return 0
+
+
+if __name__ == "__main__":
+    sys.exit(main())
diff --git a/hooks/tests/test_bash_guard.py b/hooks/tests/test_bash_guard.py
new file mode 100644
index 0000000..83cbcbb
--- /dev/null
+++ b/hooks/tests/test_bash_guard.py
@@ -0,0 +1,160 @@
+from __future__ import annotations
+
+import importlib.util
+import json
+import re
+import subprocess
+import sys
+import unittest
+from pathlib import Path
+
+HOOK = Path(__file__).resolve().parent.parent / "bash_guard.py"
+SPEC = importlib.util.spec_from_file_location("bash_guard", HOOK)
+guard = importlib.util.module_from_spec(SPEC)
+sys.modules["bash_guard"] = guard
+SPEC.loader.exec_module(guard)
+
+CWD = "/Users/kevingeng/code/kegclaude"
+
+CASES = [
+    ("rg -n 'git branch -d' docs/", None),
+    ("rg 'rm -rf|git push --force|drop table|reset --hard|git clean -f' README.md", None),
+    ("git commit -m 'guard: deny git push --force and rm -rf'", None),
+    ("cat <<'EOF' > notes.md\ngit reset --hard\nEOF", None),
+    ("git commit -m \"$(cat <<'EOF'\nAllow git branch -d; deny git branch -D and git push --force\nEOF\n)\"", None),
+    ("git branch -d feature-x", None),
+    ("git branch --delete feature-x", None),
+    ("git -C ../other branch -d done", None),
+    ("git worktree remove ../kegclaude--AGENTCONFIG-12", None),
+    ("git push origin feature-x", None),
+    ("git push --force-with-lease origin feature-x", None),
+    ("git push --force-with-lease origin HEAD:feature-x", None),
+    ("git reset --soft HEAD~1", None),
+    ("git clean -n", None),
+    ("git stash list", None),
+    ("git stash push -u -m AGENTCONFIG-12-wip", None),
+    ("git stash apply 3f2c1ab", None),
+    ("git checkout -b feature-x", None),
+    ("git checkout -- src/app.py", None),
+    ("git restore --staged .", None),
+    ("git restore src/app.py", None),
+    ("rm -rf /tmp/build-42", None),
+    ("rm -r build", None),
+    ("sqlite3 app.db 'select count(*) from users'", None),
+    ("rm -rf node_modules", "rm -rf"),
+    ("rm -rf /", "rm -rf"),
+    ("rm -fr ~/code", "rm -rf"),
+    ("rm -r -f src", "rm -rf"),
+    ("sudo rm -rf /var/lib/app", "rm -rf"),
+    ("rm -rf /tmp", "rm -rf"),
+    ("rm -rf /tmp/../etc", "rm -rf"),
+    ("rm -rf \"$HOME/x\"", "rm -rf"),
+    ("find . -name '*.pyc' | xargs rm -rf", "rm -rf"),
+    ("find src -type d -exec rm -rf {} +", "rm -rf"),
+    ("echo $(rm -rf src)", "rm -rf"),
+    ("bash -c 'cd /srv && rm -rf data'", "rm -rf"),
+    ("ssh jonas 'rm -rf /srv/app'", "rm -rf"),
+    ("git push --force origin main", "push --force"),
+    ("git push -f", "push --force"),
+    ("git push origin feature-x --force", "push --force"),
+    ("git push origin +main", "push --force"),
+    ("git push --force-with-lease", "push --force-with-lease"),
+    ("git push --force-with-lease origin main", "push --force-with-lease"),
+    ("git push --force-with-lease origin HEAD", "push --force-with-lease"),
+    ("git reset --hard", "reset --hard"),
+    ("git reset --hard origin/main", "reset --hard"),
+    ("cd repo && git reset --hard HEAD~3", "reset --hard"),
+    ("git clean -f", "clean -f"),
+    ("git clean -fdx", "clean -f"),
+    ("git branch -D feature-x", "git branch -D"),
+    ("git branch -d -f feature-x", "git branch -D"),
+    ("git branch --delete --force feature-x", "git branch -D"),
+    ("git stash", "git stash"),
+    ("git stash -u", "git stash"),
+    ("git stash pop", "git stash pop"),
+    ("git stash drop", "git stash drop"),
+    ("git stash clear", "git stash drop"),
+    ("git checkout -- .", "discard whole tree"),
+    ("git checkout .", "discard whole tree"),
+    ("git checkout HEAD -- .", "discard whole tree"),
+    ("git restore .", "discard whole tree"),
+    ("git restore --staged --worktree :/", "discard whole tree"),
+    ("git worktree remove --force ../old", "worktree remove --force"),
+    ("psql -c 'DROP TABLE users'", "drop table"),
+    ("sqlite3 app.db 'drop table users;'", "drop table"),
+    ("echo 'DROP TABLE users;' | psql app", "drop table"),
+    ("docker exec db psql -U app -c 'drop table users'", "drop table"),
+    ("psql app <<'SQL'\nDROP TABLE users;\nSQL", "drop table"),
+    ("echo 'unterminated rm -rf x", "unparsed"),
+]
+
+LEGACY_ALTERNATIVES = ["rm -rf", "git push.*--force", "drop table", "reset --hard", "git clean -f", "git branch -D"]
+
+
+def rules(command: str) -> set[str]:
+    return {denial.rule for denial in guard.check(command, CWD)}
+
+
+def run_hook(payload: object) -> subprocess.CompletedProcess[str]:
+    return subprocess.run([sys.executable, str(HOOK)], input=json.dumps(payload), capture_output=True, text=True, check=False)
+
+
+class BashGuardTableTest(unittest.TestCase):
+    def test_table(self) -> None:
+        for command, rule in CASES:
+            with self.subTest(command=command):
+                self.assertEqual(rules(command), {rule} if rule else set())
+
+    def test_table_is_large_enough(self) -> None:
+        self.assertGreaterEqual(len(CASES), 30)
+
+    def test_every_legacy_pattern_still_denied(self) -> None:
+        for alternative in LEGACY_ALTERNATIVES:
+            with self.subTest(pattern=alternative):
+                denied = [c for c, rule in CASES if rule and re.search(alternative, c, re.IGNORECASE)]
+                self.assertTrue(denied, alternative)
+
+    def test_every_denial_says_what_to_do(self) -> None:
+        for command, rule in CASES:
+            if rule:
+                with self.subTest(command=command):
+                    for denial in guard.check(command, CWD):
+                        self.assertRegex(denial.reason, r"^Refused: ")
+                        self.assertRegex(denial.reason, r"ask Kevin")
+
+    def test_branch_capital_d_names_the_merged_only_command(self) -> None:
+        reason = guard.check("git branch -D feature-x")[0].reason
+        self.assertIn("`git branch -d` (merged only); if it refuses, ask Kevin", reason)
+
+
+class AuditFalsePositiveRegressionTest(unittest.TestCase):
+    def test_rg_pattern_with_git_branch_d_is_allowed(self) -> None:
+        command = "rg -n 'git branch -d' docs/"
+        self.assertTrue(guard.LEGACY_PATTERN.search(command))
+        self.assertEqual(guard.check(command, CWD), [])
+
+
+class HookProtocolTest(unittest.TestCase):
+    def test_denied_command_prints_deny_decision(self) -> None:
+        result = run_hook({"tool_name": "Bash", "tool_input": {"command": "git branch -D x"}, "cwd": CWD})
+        decision = json.loads(result.stdout)["hookSpecificOutput"]
+        self.assertEqual(result.returncode, 0)
+        self.assertEqual(decision["hookEventName"], "PreToolUse")
+        self.assertEqual(decision["permissionDecision"], "deny")
+        self.assertIn("git branch -d", decision["permissionDecisionReason"])
+
+    def test_allowed_command_prints_nothing(self) -> None:
+        result = run_hook({"tool_name": "Bash", "tool_input": {"command": "git branch -d x"}, "cwd": CWD})
+        self.assertEqual((result.returncode, result.stdout), (0, ""))
+
+    def test_relative_rm_inside_tmp_uses_payload_cwd(self) -> None:
+        result = run_hook({"tool_name": "Bash", "tool_input": {"command": "rm -rf build"}, "cwd": "/tmp/scratch"})
+        self.assertEqual((result.returncode, result.stdout), (0, ""))
+
+    def test_unreadable_payload_prints_nothing(self) -> None:
+        result = subprocess.run([sys.executable, str(HOOK)], input="not json", capture_output=True, text=True, check=False)
+        self.assertEqual((result.returncode, result.stdout), (0, ""))
+
+
+if __name__ == "__main__":
+    unittest.main()
```
