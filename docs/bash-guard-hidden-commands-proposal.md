# Proposal: make the bash guard see hidden rm and git commands

AGENTCONFIG-57, 2026-12-24. This proposal is for Kevin's review. The fix and its tests are in the diff below. The diff is not committed, because this run may change documentation only. The live guard is unchanged.

The ticket names a prototype on Kevin's Mac (`guard-gaps.diff` and `guard-gaps-test.diff`). This run could not read it, so the diff below was written separately from the ticket's description, and the two have not been compared. Install one of them, not both.

## The gaps

Each was run against `hooks/bash_guard.py` on `main` and was allowed:

| Case | Example | Why it was missed |
|---|---|---|
| Comment | `echo hi # x`, then `rm -rf /Users/x` on the next line | Newlines were turned into `;` first, so `#` hid the rest of the command |
| Shell keyword | `for S in a; do rm -rf /Users/x; done`; also `then`, `else`, `elif`, `if`, `while`, `until`, `!` | The keyword was read as the command name |
| Glued operator | `(S=/tmp/x); rm -rf /Users/x` and `(cd a); git checkout -q -- .` | `);` was one token and not a known separator |

## What changes

- One scanner reads quotes, comments, heredocs, line continuations and operators the way bash does, before `shlex` splits the words. A comment ends at its newline. A `#` inside a word, as in `a#b` or `$#`, is not a comment.
- Leading shell keywords are skipped, like `sudo` already is.
- Glued operators are split, and commands inside `<(...)` are checked.
- A line ending in a backslash is joined to the next line. The old split at that point is checked as well, to keep its refusals.
- `bash <<< '...'` checks the quoted script.
- A command nested too deeply to check is refused. In this run that happened at 900 levels.
- If a command cannot be parsed, the part read before the error is now checked too. Before, only the old text pattern was tried.

## Checks

All in this run, on Linux with Python 3.11.

- **Tests.** The new table has 51 commands: all three cases, the problems found in review, and harmless look-alikes such as `git commit -m 'fix #57; do rm -rf later'`. All 14 tests in the file pass, also after applying the diff below to a clean copy of `main`.
- **Comparison with real bash.** Random commands were given to both guards and run in bash with stand-in `rm` and `git` programs that only write a log. In the last run, on the guard code below, 75,166 commands were tried. 1,888 that really ran a destructive command were allowed before and are refused now. Two went the other way. In both, the old guard refused by misreading the text: one was `setsid rm -rf` after a continued heredoc line, the other hit the quoted `#` gap listed below. The old guard allows a plain `setsid rm -rf`.
- **Independent review: not complete.** A separate agent found four ways the first draft lost a refusal, and all are fixed and in the tests. Its second pass confirmed those fixes and predicted three more losses and a crash on very deep nesting. Those are fixed too, but its last test script was refused by the permission system, so nobody independent has reviewed the final version.

**Not verified here:** the replay of `bash-history.log`, which is on the Mac; a live run as a Claude Code hook; macOS. `ruff` was not run.

## What Kevin may notice

- `for d in a b; do rm -rf "/tmp/$d"; done` is now refused. The guard has always refused `rm -rf` on a path with a variable, but the loop used to hide it. Expect this in the replay.
- A comment that mentions `drop table`, in a command that also runs a database client, can now be refused.

## Gaps that remain

The current guard misses these too. They are outside the three cases:

- A quoted `#` inside a quoted substitution hides the rest of that line: `echo "$(echo "a # b")"; rm -rf /Users/x`.
- Text that looks like a heredoc hides the lines after it: `echo 'use <<EOF here'`, or `echo $((1<<x))`.
- A substitution inside a heredoc body, and scripts piped to a shell with `echo '...' | bash`.
- Commands behind `coproc`, `setsid`, `builtin eval` and `trap`.

## Install (Kevin)

`~/.claude/settings.json` runs the guard straight from `/Users/kevingeng/code/kegclaude`. Applying the diff in that checkout makes it live at once, so test in a separate worktree first.

1. Make a worktree, save the diff block below as `guard.diff` in it, and run `git apply guard.diff`.
2. Run `python3 -m unittest hooks/tests/test_bash_guard.py`.
3. Save the script below as `replay.py` outside the repository, and run `python3 replay.py /Users/kevingeng/code/kegclaude/hooks/bash_guard.py hooks/bash_guard.py ~/.claude/bash-history.log`. It only reads the log and never runs a command from it. The log holds whole commands, so do not paste the output anywhere public.
4. Every "new only" entry should be a command that really is destructive, and any "old only" entry needs a look before installing. The log has no working directory, so a relative `rm -rf` in a temporary folder shows as refused by both.
5. If the replay is clean and you approve, commit the two files to `main` and update the main checkout.

```python
import importlib.util
import re
import sys


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


old, new = load("old", sys.argv[1]), load("new", sys.argv[2])
log = open(sys.argv[3], errors="replace").read()
commands = [c.rstrip("\n") for c in re.split(r"^\[\d\d:\d\d:\d\d\] ", log, flags=re.MULTILINE)[1:]]
counts = {"both": 0, "new only": 0, "old only": 0}
for command in dict.fromkeys(commands):
    before, after = old.check(command), new.check(command)
    if before and after:
        counts["both"] += 1
    elif before or after:
        label = "new only" if after else "old only"
        counts[label] += 1
        print(f"=== {label}: {', '.join(d.rule for d in before or after)}\n{command}\n")
print(len(commands), "commands;", counts)
```

## The diff

```diff
diff --git a/hooks/bash_guard.py b/hooks/bash_guard.py
index 03c1278..b4a5b15 100644
--- a/hooks/bash_guard.py
+++ b/hooks/bash_guard.py
@@ -8,13 +8,18 @@ import re
 import shlex
 import sys
 from dataclasses import dataclass
+from functools import lru_cache
 
 LEGACY_PATTERN = re.compile(r"(rm -rf|git push.*--force|drop table|reset --hard|git clean -f|git branch -[Dd])", re.IGNORECASE)
 DROP_TABLE = re.compile(r"\bdrop\s+table\b", re.IGNORECASE)
 ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
-HEREDOC = re.compile(r"(?<!<)<<(?!<)-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
+HEREDOC = re.compile(r"(?<!<)<<(?!<)-?[ \t]*(['\"]?)([A-Za-z_][^\s;&|()<>'\"`$\\]*)\1([^\s;&|()<>'\"`$\\]*)")
+CONTINUATION = "\0"
 
-SEPARATORS = frozenset({";", "&&", "||", "|", "&", "|&", ";;", "(", ")", "{", "}"})
+SEPARATORS = frozenset({";", "&&", "||", "|", "&", "|&", ";;", ";&", ";;&", "(", ")", "{", "}"})
+KEYWORDS = frozenset({"do", "then", "else", "elif", "if", "while", "until", "!"})
+PROCESS_SUBSTITUTIONS = frozenset({"<(", ">("})
+OPERATOR = re.compile(r"&>>|<<<|;;&|<\(|>\(|&&|\|\||\|&|;;|;&|>>|<<|>&|<&|&>|>\||[;&|()<>]")
 REDIRECTS = frozenset({">", ">>", "<", "<<", "<<<", ">&", "<&", "&>", "&>>", ">|"})
 SHELLS = frozenset({"sh", "bash", "zsh", "dash", "ash", "ksh"})
 DB_CLIENTS = frozenset({"psql", "sqlite3", "sqlite", "mysql", "mariadb"})
@@ -46,17 +51,137 @@ class Denial:
     reason: str
 
 
-def tokenize(command: str) -> list[str]:
-    lexer = shlex.shlex(command.replace("\n", " ; "), posix=True, punctuation_chars=";&|()<>")
+@dataclass(frozen=True)
+class Scan:
+    text: str
+    clean: str
+    words: str
+    split_words: str
+    dangling: bool
+    bodies: list[tuple[str, str]]
+
+
+def scan(command: str) -> Scan:
+    text: list[str] = []
+    clean: list[str] = []
+    words: list[str] = []
+    bodies: list[tuple[str, str]] = []
+    delimiters: list[str] = []
+    expansions: list[bool] = []
+    quote = ""
+    braces = 0
+    backtick = False
+    dangling = False
+    word_start = True
+    line_start = i = 0
+    while i < len(command):
+        char = command[i]
+        if char == "\n":
+            intro = command[line_start:i]
+            i += 1
+            for delimiter in delimiters:
+                body: list[str] = []
+                while i < len(command):
+                    end = command.find("\n", i)
+                    end = len(command) if end == -1 else end
+                    line = command[i:end]
+                    i = end + 1
+                    if line.strip() == delimiter:
+                        break
+                    body.append(line)
+                bodies.append((intro, "\n".join(body)))
+            delimiters = []
+            line_start = i
+            text.append("\n")
+            clean.append("\n")
+            words.append("\n" if quote else " ; ")
+            word_start = True
+            continue
+        if char == "#" and not quote and word_start and not braces:
+            end = command.find("\n", i)
+            end = len(command) if end == -1 else end
+            closing = command.find("`", i, end) if backtick else -1
+            end = end if closing == -1 else closing
+            text.append(command[i:end])
+            i = end
+            continue
+        if char == "\\" and quote != "'":
+            pair = command[i : i + 2]
+            if len(pair) == 1:
+                dangling = True
+                break
+            text.append(pair)
+            i += 2
+            if quote or pair != "\\\n":
+                clean.append(pair)
+                words.append(pair)
+                word_start = False
+            else:
+                words.append(CONTINUATION)
+            continue
+        heredoc = HEREDOC.match(command, i)
+        if heredoc:
+            delimiters.append(heredoc.group(2) + heredoc.group(3))
+            text.append(heredoc.group(0))
+            clean.append(" ")
+            words.append(" ")
+            i = heredoc.end()
+            word_start = False
+            continue
+        operator = None if quote else OPERATOR.match(command, i)
+        if operator:
+            found = operator.group(0)
+            expansion = found in PROCESS_SUBSTITUTIONS or (found == "(" and command[i - 1 : i] == "$")
+            if found.endswith("("):
+                expansions.append(expansion)
+            closes_expansion = found == ")" and bool(expansions) and expansions.pop()
+            text.append(found)
+            clean.append(found)
+            words.append(f"{found} " if expansion and found == "(" else f" {found} ")
+            i = operator.end()
+            word_start = not closes_expansion
+            continue
+        if char in {"'", '"'} and quote in {"", char}:
+            quote = "" if quote else char
+        if not quote and char == "`":
+            backtick = not backtick
+        if not quote and command.startswith("${", i):
+            braces += 1
+        elif not quote and char == "}" and braces:
+            braces -= 1
+        text.append(char)
+        clean.append(char)
+        words.append(char)
+        word_start = not quote and char in " \t`"
+        i += 1
+    marked = "".join(words)
+    joined = marked.replace(CONTINUATION, "")
+    split = marked.replace(CONTINUATION, "\\  ; ")
+    return Scan("".join(text), "".join(clean), joined, split, dangling, bodies)
+
+
+def tokenize(words: str) -> tuple[list[str], bool]:
+    lexer = shlex.shlex(words, posix=True, punctuation_chars=";&|()<>")
     lexer.whitespace_split = True
-    return list(lexer)
+    lexer.commenters = ""
+    tokens: list[str] = []
+    try:
+        for token in lexer:
+            tokens.append(token)
+    except ValueError:
+        return tokens, False
+    return tokens, True
 
 
 def segments(tokens: list[str]) -> list[list[str]]:
     out: list[list[str]] = [[]]
     skip_next = False
     for token in tokens:
-        if skip_next:
+        if token in PROCESS_SUBSTITUTIONS:
+            out[-1].append(token)
+            out.append([])
+            skip_next = False
+        elif skip_next:
             skip_next = False
         elif token in SEPARATORS:
             out.append([])
@@ -77,26 +202,6 @@ def short_flags(word: str) -> str:
     return word[1:] if word.startswith("-") and not word.startswith("--") and len(word) > 1 else ""
 
 
-def split_heredocs(command: str) -> tuple[str, list[tuple[str, str]]]:
-    lines = command.split("\n")
-    kept: list[str] = []
-    bodies: list[tuple[str, str]] = []
-    i = 0
-    while i < len(lines):
-        line = lines[i]
-        kept.append(line)
-        i += 1
-        for match in HEREDOC.finditer(line):
-            delimiter = match.group(2)
-            body: list[str] = []
-            while i < len(lines) and lines[i].strip() != delimiter:
-                body.append(lines[i])
-                i += 1
-            i += 1
-            bodies.append((line, "\n".join(body)))
-    return "\n".join(kept), bodies
-
-
 def substitutions(command: str) -> list[str]:
     found: list[str] = []
     in_single = in_double = False
@@ -129,7 +234,7 @@ def substitutions(command: str) -> list[str]:
 def strip_prefixes(argv: list[str]) -> list[str]:
     while argv:
         head = basename(argv[0])
-        if ASSIGNMENT.match(argv[0]):
+        if argv[0] in KEYWORDS or ASSIGNMENT.match(argv[0]):
             argv = argv[1:]
         elif head in PREFIX_VALUE_OPTS:
             value_opts = PREFIX_VALUE_OPTS[head]
@@ -392,20 +497,38 @@ def check_argv(argv: list[str], cwd: str | None) -> tuple[list[Denial], bool]:
 
 
 def heads(line: str) -> set[str]:
-    try:
-        argvs = [strip_prefixes(seg) for seg in segments(tokenize(line))]
-    except ValueError:
+    scanned = scan(line)
+    tokens, complete = tokenize(scanned.words)
+    split_tokens, split_complete = tokenize(scanned.split_words)
+    if not (complete and split_complete):
         return set(SHELLS)
+    argvs = [strip_prefixes(seg) for seg in [*segments(tokens), *segments(split_tokens)]]
     return {basename(argv[0]) for argv in argvs if argv}
 
 
+def here_strings(tokens: list[str]) -> list[str]:
+    found: list[str] = []
+    for i, token in enumerate(tokens[:-1]):
+        before = segments(tokens[:i]) if token == "<<<" else []
+        argv = strip_prefixes(before[-1]) if before else []
+        if argv and basename(argv[0]) in SHELLS | {"ssh"}:
+            found.append(tokens[i + 1])
+    return found
+
+
+@lru_cache(maxsize=1024)
 def check_command(command: str, cwd: str | None) -> tuple[list[Denial], bool]:
-    text, bodies = split_heredocs(command)
+    scanned = scan(command)
     denials: list[Denial] = []
     uses_db = False
-    try:
-        tokens = tokenize(text)
-    except ValueError:
+    tokens, complete = tokenize(scanned.words)
+    argvs = segments(tokens)
+    scripts = here_strings(tokens)
+    if scanned.split_words != scanned.words:
+        split_tokens, _ = tokenize(scanned.split_words)
+        argvs += segments(split_tokens)
+        scripts += here_strings(split_tokens)
+    if scanned.dangling or not complete:
         match = LEGACY_PATTERN.search(command)
         if match:
             denials.append(
@@ -415,16 +538,15 @@ def check_command(command: str, cwd: str | None) -> tuple[list[Denial], bool]:
                     f"Fix the quoting and run it again; {ASK}.",
                 )
             )
-        return denials, False
-    for inner in substitutions(text):
+    for inner in dict.fromkeys([*substitutions(scanned.text), *substitutions(scanned.clean), *scripts]):
         found, db = check_command(inner, cwd)
         denials += found
         uses_db = uses_db or db
-    for argv in segments(tokens):
+    for argv in argvs:
         found, db = check_argv(argv, cwd)
         denials += found
         uses_db = uses_db or db
-    for intro, body in bodies:
+    for intro, body in scanned.bodies:
         if heads(intro) & (SHELLS | {"ssh"}):
             found, db = check_command(body, cwd)
             denials += found
@@ -433,7 +555,11 @@ def check_command(command: str, cwd: str | None) -> tuple[list[Denial], bool]:
 
 
 def check(command: str, cwd: str | None = None) -> list[Denial]:
-    denials, uses_db = check_command(command, cwd)
+    try:
+        found, uses_db = check_command(command, cwd)
+    except RecursionError:
+        return [Denial("unparsed", f"Refused: the command is nested too deeply to check. Split it into simpler commands; {ASK}.")]
+    denials = [*found]
     if uses_db and DROP_TABLE.search(command):
         denials.append(Denial("drop table", "Refused: `DROP TABLE` sent to a database client. If the table really must go, ask Kevin to run it."))
     return denials
diff --git a/hooks/tests/test_bash_guard.py b/hooks/tests/test_bash_guard.py
index 83cbcbb..a686670 100644
--- a/hooks/tests/test_bash_guard.py
+++ b/hooks/tests/test_bash_guard.py
@@ -5,8 +5,10 @@ import json
 import re
 import subprocess
 import sys
+import time
 import unittest
 from pathlib import Path
+from unittest import mock
 
 HOOK = Path(__file__).resolve().parent.parent / "bash_guard.py"
 SPEC = importlib.util.spec_from_file_location("bash_guard", HOOK)
@@ -88,6 +90,60 @@ CASES = [
     ("echo 'unterminated rm -rf x", "unparsed"),
 ]
 
+HIDDEN_CASES = [
+    ("echo hi # x\nrm -rf /Users/x", "rm -rf"),
+    ("echo hi # it's\nrm -rf /Users/x", "rm -rf"),
+    ("echo a#b; rm -rf /Users/x", "rm -rf"),
+    ("echo $#; rm -rf /Users/x", "rm -rf"),
+    ("echo $(x)#; rm -rf /Users/x", "rm -rf"),
+    ("bash -c 'echo hi # x\nrm -rf /Users/x'", "rm -rf"),
+    ("echo hi # <<EOF\nrm -rf /Users/x\nEOF", "rm -rf"),
+    ("git checkout -- . # it's", "discard whole tree"),
+    ("for S in a; do rm -rf /Users/x; done", "rm -rf"),
+    ("if true; then rm -rf /Users/x; fi", "rm -rf"),
+    ("if false; then :; else rm -rf /Users/x; fi", "rm -rf"),
+    ("if false; then :; elif rm -rf /Users/x; then :; fi", "rm -rf"),
+    ("if rm -rf /Users/x; then :; fi", "rm -rf"),
+    ("while rm -rf /Users/x; do :; done", "rm -rf"),
+    ("until rm -rf /Users/x; do :; done", "rm -rf"),
+    ("! rm -rf /Users/x", "rm -rf"),
+    ("if true; then bash <<EOF\nrm -rf /Users/x\nEOF\nfi", "rm -rf"),
+    ("(S=/tmp/x); rm -rf /Users/x", "rm -rf"),
+    ("(cd a); git checkout -q -- .", "discard whole tree"),
+    ("(cd a)&&git checkout -q -- .", "discard whole tree"),
+    ("diff <(rm -rf /Users/x) b", "rm -rf"),
+    ("rm -rf \\\n  /Users/x", "rm -rf"),
+    ("rm -rf ');' /Users/x", "rm -rf"),
+    ("bash -c 'cat <<EOF\nhi\nEOF\nrm -rf /Users/x'", "rm -rf"),
+    ("ssh host 'cat <<EOF\nhi\nEOF\ngit reset --hard'", "reset --hard"),
+    ("eval 'cat <<EOF\nhi\nEOF\nrm -rf /Users/x'", "rm -rf"),
+    ('bash -c "cat <<EOF\nhi\nEOF\ngit checkout -- ."', "discard whole tree"),
+    ("git commit -m 'shift <<\nfix'\nrm -rf /Users/x", "rm -rf"),
+    ("echo $((1 <<\nx))\nrm -rf /Users/x", "rm -rf"),
+    ("bash <<EOF\ngit checkout -q -- . \\\n", "discard whole tree"),
+    ("git checkout -- . && echo \"$(echo \"a # b\")\" <<EOF\nit's\nEOF", "discard whole tree"),
+    ("cat <<EOF \\\n && rm -rf /Users/x\nhi\nEOF", "rm -rf"),
+    ("setsid \\\n rm -rf /Users/x", "rm -rf"),
+    ("docker exec box \\\n rm -rf /data", "rm -rf"),
+    ("setsid \\\n bash <<EOF\ngit checkout -q -- .\nEOF", "discard whole tree"),
+    ("bash <<< 'rm -rf /Users/x'", "rm -rf"),
+    ("cat <<< 'rm -rf /Users/x'", None),
+    ("echo 'rm -rf /Users/x' | bash \\", "unparsed"),
+    ("<<E:F rm -rf /Users/x\nhi\nE:F", "rm -rf"),
+    ("<<E-F rm -rf /Users/x\nhi\nE-F", "rm -rf"),
+    ("<<'EOF'x rm -rf /Users/x\nhi\nEOFx", "rm -rf"),
+    ("echo ${x/ # /}; rm -rf /Users/x", "rm -rf"),
+    ("echo `echo a # b`; rm -rf /Users/x", "rm -rf"),
+    ("cat <<'E-F'\n# see\ngit reset --hard\nE-F", None),
+    ("echo hi # rm -rf /Users/x", None),
+    ("# git checkout -- .\ngit status", None),
+    ("for S in a; do rm -rf /tmp/$$/x 2>/dev/null || true; done; echo 'do rm -rf /x'", "rm -rf"),
+    ("for S in a b; do rm -rf /tmp/build-42; done", None),
+    ("if git diff --quiet; then git checkout -- src/app.py; fi", None),
+    ("(cd /tmp/x); git status 2>&1 | grep 'do rm -rf /x'", None),
+    ("git commit -m 'fix #57; do rm -rf later'", None),
+]
+
 LEGACY_ALTERNATIVES = ["rm -rf", "git push.*--force", "drop table", "reset --hard", "git clean -f", "git branch -D"]
 
 
@@ -105,6 +161,27 @@ class BashGuardTableTest(unittest.TestCase):
             with self.subTest(command=command):
                 self.assertEqual(rules(command), {rule} if rule else set())
 
+    def test_hidden_commands(self) -> None:
+        for command, rule in HIDDEN_CASES:
+            with self.subTest(command=command):
+                self.assertEqual(rules(command), {rule} if rule else set())
+
+    def test_repeated_check_gives_the_same_answer(self) -> None:
+        command = "psql -c 'DROP TABLE users'"
+        self.assertEqual(guard.check(command, CWD), guard.check(command, CWD))
+
+    def test_too_deep_to_check_is_refused(self) -> None:
+        with mock.patch.object(guard, "check_command", side_effect=RecursionError):
+            self.assertEqual(rules("echo hi"), {"unparsed"})
+
+    def test_deep_nesting_is_fast(self) -> None:
+        command = "rm -rf /Users/x"
+        for _ in range(40):
+            command = f"echo $(echo a;{command})"
+        started = time.monotonic()
+        self.assertEqual(rules(command), {"rm -rf"})
+        self.assertLess(time.monotonic() - started, 5)
+
     def test_table_is_large_enough(self) -> None:
         self.assertGreaterEqual(len(CASES), 30)
 
```
