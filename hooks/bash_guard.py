#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import posixpath
import re
import shlex
import sys
from dataclasses import dataclass

LEGACY_PATTERN = re.compile(r"(rm -rf|git push.*--force|drop table|reset --hard|git clean -f|git branch -[Dd])", re.IGNORECASE)
DROP_TABLE = re.compile(r"\bdrop\s+table\b", re.IGNORECASE)
ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
HEREDOC = re.compile(r"(?<!<)<<(?!<)-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")

SEPARATORS = frozenset({";", "&&", "||", "|", "&", "|&", ";;", "(", ")", "{", "}"})
REDIRECTS = frozenset({">", ">>", "<", "<<", "<<<", ">&", "<&", "&>", "&>>", ">|"})
SHELLS = frozenset({"sh", "bash", "zsh", "dash", "ash", "ksh"})
DB_CLIENTS = frozenset({"psql", "sqlite3", "sqlite", "mysql", "mariadb"})
DEFAULT_BRANCHES = frozenset({"main", "master"})
WHOLE_TREE = frozenset({".", "./", ":/", ":/.", "*", ":(top)", ":(top)."})
TMP_ROOTS = ("/tmp", "/private/tmp")

PREFIX_VALUE_OPTS = {
    "sudo": frozenset({"-u", "-g", "-h", "-C", "-D", "-p", "-r", "-t", "-U", "-T"}),
    "env": frozenset({"-u", "--unset", "-C", "--chdir", "-S", "--split-string"}),
    "nice": frozenset({"-n", "--adjustment"}),
    "timeout": frozenset({"-s", "--signal", "-k", "--kill-after"}),
    "command": frozenset(),
    "exec": frozenset({"-a"}),
    "nohup": frozenset(),
    "time": frozenset({"-f", "--format", "-o", "--output"}),
    "xargs": frozenset({"-I", "-L", "-n", "-P", "-s", "-d", "-E", "-a", "--arg-file", "--delimiter", "--max-args", "--max-procs"}),
}
GIT_GLOBAL_VALUE_OPTS = frozenset({"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env"})
PUSH_VALUE_OPTS = frozenset({"-o", "--push-option", "--repo", "--receive-pack", "--exec"})
SSH_VALUE_OPTS = frozenset("BbcDEeFIiJLlmOoPpQRSWw")

ASK = "if it is really needed, ask Kevin to run it"

SCRIPT_MAX_BYTES = 200_000
SCRIPT_MAX_DEPTH = 3
SOURCE_WORDS = frozenset({"source", "."})
CD_WORDS = frozenset({"cd", "pushd"})
KEYWORDS = frozenset({"do", "then", "else", "elif", "if", "while", "until", "!"})
SHELL_SHEBANG = re.compile(r"^#!.*\b(sh|bash|zsh|dash|ash|ksh)\b")
COMMENT_LINE = re.compile(r"(?m)^[ \t]*#.*$")
LINE_BREAKS = frozenset("\n;&|()")
HOME_PREFIXES = ("$HOME", "${HOME}")
REMOTE_HOME = "/remote-home"
SAFE_TMP_NAME = re.compile(r"/tmp/(?:[\w.-]|\$\$|\$USER)+")


@dataclass(frozen=True)
class Denial:
    rule: str
    reason: str


def tokenize(command: str) -> list[str]:
    lexer = shlex.shlex(command.replace("\n", " ; "), posix=True, punctuation_chars=";&|()<>")
    lexer.whitespace_split = True
    return list(lexer)


def segments(tokens: list[str]) -> list[list[str]]:
    out: list[list[str]] = [[]]
    skip_next = False
    for token in tokens:
        if skip_next:
            skip_next = False
        elif token in SEPARATORS:
            out.append([])
        elif token in REDIRECTS:
            if out[-1] and out[-1][-1].isdigit():
                out[-1].pop()
            skip_next = True
        else:
            out[-1].append(token)
    return [seg for seg in out if seg]


def basename(word: str) -> str:
    return word.rsplit("/", 1)[-1]


def short_flags(word: str) -> str:
    return word[1:] if word.startswith("-") and not word.startswith("--") and len(word) > 1 else ""


def split_heredocs(command: str) -> tuple[str, list[tuple[str, str]]]:
    lines = command.split("\n")
    kept: list[str] = []
    bodies: list[tuple[str, str]] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        kept.append(line)
        i += 1
        for match in HEREDOC.finditer(line):
            delimiter = match.group(2)
            body: list[str] = []
            while i < len(lines) and lines[i].strip() != delimiter:
                body.append(lines[i])
                i += 1
            i += 1
            bodies.append((line, "\n".join(body)))
    return "\n".join(kept), bodies


def substitutions(command: str) -> list[str]:
    found: list[str] = []
    in_single = in_double = False
    i = 0
    while i < len(command):
        char = command[i]
        if char == "\\" and not in_single:
            i += 2
            continue
        if char == "'" and not in_double:
            in_single = not in_single
        elif char == '"' and not in_single:
            in_double = not in_double
        elif not in_single and char == "`":
            end = command.find("`", i + 1)
            end = len(command) if end == -1 else end
            found.append(command[i + 1 : end])
            i = end
        elif not in_single and command.startswith("$(", i):
            depth, j = 1, i + 2
            while j < len(command) and depth:
                depth += {"(": 1, ")": -1}.get(command[j], 0)
                j += 1
            found.append(command[i + 2 : j - 1])
            i = j - 1
        i += 1
    return found


def strip_prefixes(argv: list[str]) -> list[str]:
    while argv:
        head = basename(argv[0])
        if ASSIGNMENT.match(argv[0]):
            argv = argv[1:]
        elif head in PREFIX_VALUE_OPTS:
            value_opts = PREFIX_VALUE_OPTS[head]
            argv = argv[1:]
            while argv and argv[0].startswith("-") and argv[0] != "-":
                argv = argv[2:] if argv[0] in value_opts else argv[1:]
            if head == "timeout" and argv:
                argv = argv[1:]
            if head == "xargs" and argv and basename(argv[0]) == "rm":
                return [*argv, "$XARGS"]
        else:
            break
    return argv


def split_options(args: list[str], value_opts: frozenset[str]) -> tuple[list[str], list[str]]:
    opts: list[str] = []
    i = 0
    while i < len(args) and args[i].startswith("-") and args[i] != "-":
        if args[i] == "--":
            return opts, args[i + 1 :]
        opts.append(args[i])
        if args[i] in value_opts:
            i += 1
        i += 1
    return opts, args[i:]


def under_tmp(path: str, cwd: str | None) -> bool:
    if "$" in path or path.startswith("~") or path.startswith("-"):
        return False
    if not path.startswith("/"):
        if not cwd:
            return False
        path = posixpath.join(cwd, path)
    normal = posixpath.normpath(path)
    roots = [*TMP_ROOTS, os.environ.get("TMPDIR", "").rstrip("/")]
    return any(root and normal.startswith(root + "/") for root in roots)


def check_rm(args: list[str], cwd: str | None) -> list[Denial]:
    recursive = force = False
    targets: list[str] = []
    options_done = False
    for word in args:
        if not options_done and word == "--":
            options_done = True
        elif not options_done and word.startswith("--"):
            recursive = recursive or word == "--recursive"
            force = force or word == "--force"
        elif not options_done and short_flags(word):
            recursive = recursive or bool(set(short_flags(word)) & {"r", "R"})
            force = force or "f" in short_flags(word)
        else:
            targets.append(word)
    if not (recursive and force) or not targets:
        return []
    outside = [t for t in targets if not under_tmp(t, cwd)]
    if not outside:
        return []
    shown = "the paths from xargs" if outside == ["$XARGS"] else " ".join(t for t in outside if t != "$XARGS")
    return [
        Denial(
            "rm -rf",
            f"Refused: `rm -rf` on {shown}, which is outside /tmp. Delete named files with `rm FILE`, "
            f"or remove a finished worktree with `git worktree remove PATH`; {ASK}.",
        )
    ]


def push_destinations(words: list[str]) -> list[str]:
    refspecs = words[1:]
    return [spec.lstrip("+").split(":")[-1].removeprefix("refs/heads/") for spec in refspecs]


def check_push(args: list[str]) -> list[Denial]:
    lease = force = False
    words: list[str] = []
    skip_next = False
    for word in args:
        if skip_next:
            skip_next = False
        elif word.startswith("--force-with-lease") or word == "--force-if-includes":
            lease = True
        elif word == "--force" or "f" in short_flags(word):
            force = True
        elif word in PUSH_VALUE_OPTS:
            skip_next = True
        elif not word.startswith("-"):
            words.append(word)
    force = force or any(word.startswith("+") for word in words[1:])
    if force:
        return [
            Denial(
                "push --force",
                "Refused: force push. Push normally; on your own non-default branch use "
                "`git push --force-with-lease origin BRANCH`; never rewrite main or master, ask Kevin.",
            )
        ]
    if not lease:
        return []
    destinations = push_destinations(words)
    if destinations and not any(d in DEFAULT_BRANCHES or d in {"HEAD", ""} for d in destinations):
        return []
    return [
        Denial(
            "push --force-with-lease",
            "Refused: `--force-with-lease` needs an explicit non-default branch, for example "
            "`git push --force-with-lease origin my-branch`; main and master are never force-pushed, ask Kevin.",
        )
    ]


def whole_tree(paths: list[str]) -> bool:
    return any(path.rstrip("/") in {"", "."} or path in WHOLE_TREE for path in paths)


def check_checkout(args: list[str]) -> list[Denial]:
    if "--" in args:
        paths = args[args.index("--") + 1 :]
    else:
        paths = [word for word in args if not word.startswith("-") or word in WHOLE_TREE]
    if whole_tree(paths):
        return [discard_denial("git checkout")]
    return []


def check_restore(args: list[str]) -> list[Denial]:
    staged = any(word in {"--staged", "-S"} or (short_flags(word) and "S" in short_flags(word)) for word in args)
    worktree = any(word in {"--worktree", "-W"} or (short_flags(word) and "W" in short_flags(word)) for word in args)
    if staged and not worktree:
        return []
    _, paths = split_options(args, frozenset({"-s", "--source", "--pathspec-from-file"}))
    if whole_tree(paths) or "--pathspec-from-file" in " ".join(args):
        return [discard_denial("git restore")]
    return []


def discard_denial(what: str) -> Denial:
    return Denial(
        "discard whole tree",
        f"Refused: `{what}` of the whole tree discards every uncommitted change, other sessions' too. "
        f"Restore named files with `git restore PATH`, or commit a WIP first; {ASK}.",
    )


def check_stash(args: list[str]) -> list[Denial]:
    sub = args[0] if args and not args[0].startswith("-") else "push"
    rest = args[1:] if args and not args[0].startswith("-") else args
    stash_help = (
        "The stash is shared by every worktree and session. Use a WIP commit, or "
        "`git stash push -u -m UNIQUE-TAG`, then `git stash apply SHA` and drop your entry by its tag; if neither fits, ask Kevin."
    )
    has_message = any(w in {"-m", "--message"} or w.startswith("--message=") or (short_flags(w).endswith("m")) for w in rest)
    if sub in {"push", "save"} and (has_message or sub == "save" and rest):
        return []
    if sub in {"push", "save"}:
        return [Denial("git stash", f"Refused: `git stash` without a unique message. {stash_help}")]
    if sub == "pop":
        return [Denial("git stash pop", f"Refused: `git stash pop` can take another session's entry. {stash_help}")]
    if sub == "clear" or (sub == "drop" and not [w for w in rest if not w.startswith("-")]):
        return [Denial("git stash drop", f"Refused: `git stash {sub}` without a named entry can delete another session's work. {stash_help}")]
    return []


def check_branch(args: list[str]) -> list[Denial]:
    flags = "".join(short_flags(word) for word in args)
    delete = "d" in flags or "D" in flags or "--delete" in args
    forced = "D" in flags or (delete and ("f" in flags or "--force" in args))
    if forced:
        return [Denial("git branch -D", "Refused: `git branch -D`. Use `git branch -d` (merged only); if it refuses, ask Kevin.")]
    return []


def check_git(args: list[str]) -> list[Denial]:
    _, words = split_options(args, GIT_GLOBAL_VALUE_OPTS)
    if not words:
        return []
    sub, rest = words[0], words[1:]
    if sub == "push":
        return check_push(rest)
    if sub == "reset" and "--hard" in rest:
        return [
            Denial(
                "reset --hard",
                "Refused: `git reset --hard` discards uncommitted work. Commit a WIP first, or move the branch with "
                f"`git reset --keep REF`, which refuses to drop changes; {ASK}.",
            )
        ]
    if sub == "clean" and any(word == "--force" or "f" in short_flags(word) for word in rest):
        return [
            Denial(
                "clean -f",
                f"Refused: `git clean -f` deletes untracked files for good. Run `git clean -n` to list them and remove named files; {ASK}.",
            )
        ]
    if sub == "branch":
        return check_branch(rest)
    if sub == "stash":
        return check_stash(rest)
    if sub == "checkout":
        return check_checkout(rest)
    if sub == "restore":
        return check_restore(rest)
    if sub == "worktree" and rest[:1] == ["remove"] and any(w == "--force" or "f" in short_flags(w) for w in rest[1:]):
        return [
            Denial(
                "worktree remove --force",
                "Refused: `git worktree remove --force` deletes uncommitted work. Use `git worktree remove PATH`; if it refuses, ask Kevin.",
            )
        ]
    return []


def ssh_remote(args: list[str]) -> str | None:
    i = 0
    while i < len(args) and args[i].startswith("-"):
        if len(args[i]) == 2 and args[i][1] in SSH_VALUE_OPTS:
            i += 1
        i += 1
    return " ".join(args[i + 1 :]) if i + 1 < len(args) else None


def check_find_exec(args: list[str], cwd: str | None) -> list[Denial]:
    denials: list[Denial] = []
    for i, word in enumerate(args):
        if word in {"-exec", "-execdir", "-ok", "-okdir"}:
            inner = []
            for part in args[i + 1 :]:
                if part in {";", "+"}:
                    break
                inner.append(part)
            denials += check_argv(inner, cwd)[0]
    return denials


def check_argv(argv: list[str], cwd: str | None) -> tuple[list[Denial], bool]:
    argv = strip_prefixes(argv)
    if not argv:
        return [], False
    head, rest = basename(argv[0]), argv[1:]
    uses_db = any(basename(word) in DB_CLIENTS for word in argv)
    if head == "git":
        return check_git(rest), uses_db
    if head == "rm":
        return check_rm(rest, cwd), uses_db
    if head == "find":
        return check_find_exec(rest, cwd), uses_db
    if head == "eval":
        return check_command(" ".join(rest), cwd)
    if head in SHELLS:
        opts, words = split_options(rest, frozenset({"-o", "-O"}))
        if any("c" in short_flags(o) for o in opts) and words:
            return check_command(words[0], cwd)
        return [], uses_db
    if head == "ssh":
        remote = ssh_remote(rest)
        return check_command(remote, None) if remote else ([], uses_db)
    return [], uses_db


def heads(line: str) -> set[str]:
    try:
        argvs = [strip_prefixes(seg) for seg in segments(tokenize(line))]
    except ValueError:
        return set(SHELLS)
    return {basename(argv[0]) for argv in argvs if argv}


def check_command(command: str, cwd: str | None) -> tuple[list[Denial], bool]:
    text, bodies = split_heredocs(command)
    denials: list[Denial] = []
    uses_db = False
    try:
        tokens = tokenize(text)
    except ValueError:
        match = LEGACY_PATTERN.search(command)
        if match:
            denials.append(
                Denial(
                    "unparsed",
                    f"Refused: the command could not be parsed and contains `{match.group(0)}`. "
                    f"Fix the quoting and run it again; {ASK}.",
                )
            )
        return denials, False
    for inner in substitutions(text):
        found, db = check_command(inner, cwd)
        denials += found
        uses_db = uses_db or db
    for argv in segments(tokens):
        found, db = check_argv(argv, cwd)
        denials += found
        uses_db = uses_db or db
    for intro, body in bodies:
        if heads(intro) & (SHELLS | {"ssh"}):
            found, db = check_command(body, cwd)
            denials += found
            uses_db = uses_db or db
    return denials, uses_db


def is_redirect_char(text: str, i: int) -> bool:
    before = text[i - 1] if i else ""
    after = text[i + 1] if i + 1 < len(text) else ""
    return (text[i] in "&|" and before in {">", "<"}) or (text[i] == "&" and after == ">")


def script_lines(text: str) -> list[str]:
    lines: list[str] = []
    current: list[str] = []
    quote = ""
    i = 0
    while i < len(text):
        char = text[i]
        if char == "\\" and quote != "'":
            pair = text[i : i + 2]
            current.append("" if pair == "\\\n" else pair)
            i += 2
            continue
        if quote:
            quote = "" if char == quote else quote
            current.append(char)
        elif char in {"'", '"'}:
            quote = char
            current.append(char)
        elif char == "#" and (i == 0 or text[i - 1] in " \t" or text[i - 1] in LINE_BREAKS):
            end = text.find("\n", i)
            i = len(text) if end == -1 else end
            continue
        elif char in LINE_BREAKS and not is_redirect_char(text, i):
            lines.append("".join(current))
            current = []
        else:
            current.append(char)
        i += 1
    lines.append("".join(current))
    return [line.strip() for line in lines if line.strip()]


def without_keywords(argv: list[str]) -> list[str]:
    while argv and argv[0] in KEYWORDS:
        argv = argv[1:]
    return strip_prefixes(argv)


def expand_home(word: str) -> str:
    for prefix in HOME_PREFIXES:
        if word == prefix or word.startswith(prefix + "/"):
            return "~" + word[len(prefix) :]
    return word


def change_directory(args: list[str], here: str | None) -> str | None:
    words = [expand_home(word) for word in args if not word.startswith("-")] or [os.path.expanduser("~")]
    if "$" in words[0] or "`" in words[0]:
        return None
    target = os.path.expanduser(words[0])
    if target.startswith("/"):
        return posixpath.normpath(target)
    return posixpath.normpath(posixpath.join(here, target)) if here else None


def script_operand(argv: list[str]) -> tuple[str, bool] | None:
    head, rest = basename(argv[0]), argv[1:]
    if argv[0] in SOURCE_WORDS:
        return (rest[0], False) if rest else None
    if head in SHELLS:
        opts, words = split_options(rest, frozenset({"-o", "-O"}))
        if any(o.startswith("-") and o[-1:] in {"o", "O"} and len(o) > 2 for o in opts):
            words = words[1:]
        skipped = any(set(short_flags(o)) & {"c", "n"} for o in opts)
        return (words[0], False) if words and not skipped else None
    return (argv[0], True) if "/" in argv[0] else None


def read_script(path: str, direct: bool) -> str | None:
    try:
        if not os.path.isfile(path) or os.path.getsize(path) > SCRIPT_MAX_BYTES:
            return None
        with open(path, encoding="utf-8", errors="replace") as handle:
            text = handle.read()
    except (OSError, ValueError):
        return None
    if "\0" in text:
        return None
    if not direct:
        return text
    if text.startswith("#!"):
        return text if SHELL_SHEBANG.match(text) else None
    return text if path.endswith(".sh") else None


def checkable_rm_target(word: str, here: str | None) -> bool:
    if "$" in word and ".." not in word and SAFE_TMP_NAME.fullmatch(word):
        return False
    if word == "$XARGS" or word.startswith(("-", "/", "~", *HOME_PREFIXES)):
        return True
    return "$" not in word and here is not None


def scratch_git(args: list[str], here: str | None) -> bool:
    opts, words = split_options(args, GIT_GLOBAL_VALUE_OPTS)
    if words[:1] == ["push"] or any(o.startswith(("--git-dir", "--work-tree")) for o in opts):
        return False
    if opts.count("-C") > 1:
        return False
    if "-C" in opts and args.index("-C") + 1 < len(args):
        target = expand_home(args[args.index("-C") + 1])
        if target.startswith("~"):
            return False
        return "$" in target or under_tmp(target, here)
    return here is None or under_tmp(posixpath.join(here, "x"), None)


def script_argv_denials(argv: list[str], here: str | None) -> tuple[list[Denial], bool]:
    head, rest = basename(argv[0]), argv[1:]
    if head == "git" and scratch_git(rest, here):
        return [], False
    if head == "rm":
        argv = [argv[0], *[word for word in rest if checkable_rm_target(word, here)]]
    return check_argv(argv, here)


@dataclass
class Scan:
    cwd: str | None
    seen: set[str]
    denials: list[Denial]
    uses_db: bool = False

    def command(self, text: str, here: str | None, script: str | None, depth: int) -> None:
        source = COMMENT_LINE.sub("", text) if script else text
        text, bodies = split_heredocs(source)
        for line in script_lines(text):
            try:
                argvs = [without_keywords(seg) for seg in segments(tokenize(line))]
            except ValueError:
                argvs = []
                match = LEGACY_PATTERN.search(line)
                if script and match:
                    self.refuse(script, line, [Denial("unparsed", f"`{match.group(0)}` in a line that could not be parsed.")])
            for argv in filter(None, argvs):
                if basename(argv[0]) in CD_WORDS:
                    here = change_directory(argv[1:], here)
                    continue
                remote = ssh_remote(argv[1:]) if basename(argv[0]) == "ssh" else None
                if script and remote and depth < SCRIPT_MAX_DEPTH:
                    self.command(remote, REMOTE_HOME, script, depth + 1)
                    continue
                if script:
                    found, db = script_argv_denials(argv, here)
                    self.refuse(script, line, found)
                    self.uses_db = self.uses_db or db
                self.follow(argv, here, depth)
            if script:
                for inner in substitutions(line):
                    self.command(inner, here, script, depth)
        if script and self.uses_db and DROP_TABLE.search(source):
            self.refuse(script, "DROP TABLE", [Denial("drop table", "`DROP TABLE` sent to a database client.")])
        for intro, body in bodies:
            intro_heads = heads(intro)
            if intro_heads & (SHELLS | {"ssh"}):
                self.command(body, REMOTE_HOME if "ssh" in intro_heads else here, script, depth)

    def refuse(self, script: str, line: str, found: list[Denial]) -> None:
        for denial in found:
            reason = f"Refused: the script {script} contains `{line[:80]}`. {denial.reason}"
            self.denials.append(Denial(denial.rule, reason))

    def follow(self, argv: list[str], here: str | None, depth: int) -> None:
        opts, words = split_options(argv[1:], frozenset({"-o", "-O"}))
        if basename(argv[0]) in SHELLS and words and any("c" in short_flags(o) for o in opts):
            if depth < SCRIPT_MAX_DEPTH:
                self.command(words[0], here, None, depth + 1)
            return
        operand = script_operand(argv)
        if not operand or "$" in expand_home(operand[0]) or depth >= SCRIPT_MAX_DEPTH:
            return
        path = os.path.expanduser(expand_home(operand[0]))
        if not path.startswith("/"):
            base = here or self.cwd
            if not base:
                return
            path = posixpath.join(base, path)
        path = posixpath.normpath(path)
        key = f"{path}\0{here}\0{operand[1]}"
        if key in self.seen:
            return
        self.seen.add(key)
        text = read_script(path, operand[1])
        if text is not None:
            self.command(text, here, path, depth + 1)


def check_scripts(command: str, cwd: str | None) -> list[Denial]:
    scan = Scan(cwd, set(), [])
    try:
        scan.command(command, cwd, None, 0)
    except (ValueError, IndexError, RecursionError):
        return scan.denials
    return scan.denials


def check(command: str, cwd: str | None = None) -> list[Denial]:
    denials, uses_db = check_command(command, cwd)
    if uses_db and DROP_TABLE.search(command):
        denials.append(Denial("drop table", "Refused: `DROP TABLE` sent to a database client. If the table really must go, ask Kevin to run it."))
    return denials + check_scripts(command, cwd)


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        command = payload["tool_input"]["command"]
    except (ValueError, KeyError, TypeError):
        return 0
    if not isinstance(command, str):
        return 0
    cwd = payload.get("cwd") if isinstance(payload.get("cwd"), str) else None
    denials = check(command, cwd)
    if denials:
        reason = " ".join(dict.fromkeys(d.reason for d in denials))
        decision = {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}
        print(json.dumps({"hookSpecificOutput": decision}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
