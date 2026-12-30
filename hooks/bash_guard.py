#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import posixpath
import re
import shlex
import sys
from dataclasses import dataclass
from itertools import dropwhile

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
CD_COMMANDS = frozenset({"cd", "pushd"})
SHELL_KEYWORDS = frozenset({"if", "then", "else", "elif", "do", "while", "until", "!", "builtin"})
MAX_POSSIBLE_DIRS = 16
GH_METHOD_FLAG = re.compile(r"^(?:--method(?:=|$)|-i*X=?)(.*)$")
CHDIR_OPTS = {"env": ("C", "--chdir", "--c"), "sudo": ("D", "--chdir", "--chd")}
UNKNOWN_PATH = "$UNKNOWN"
LITERAL_OPERATORS = {";": "\x01", "(": "\x02", ")": "\x03"}
OPERATORS_BY_MARK = str.maketrans({mark: operator for operator, mark in LITERAL_OPERATORS.items()})
LITERAL_OPERATOR = re.compile(r"""\\(.)|(['"])([;()])\2|'[^']*'|"(?:\\.|[^"\\])*\"""", re.DOTALL)
EXEC_ACTIONS = frozenset({"-exec", "-execdir", "-ok", "-okdir"})
EXEC_IN_FOUND_DIR = frozenset({"-execdir", "-okdir"})
FIND_FLAG_CLUSTER = re.compile(r"^-[HLPEXdsx]+$")
FIND_PATH_FLAG = re.compile(r"^-[HLPEXdsx]*f$")
FIND_PRIMARY = re.compile(r"^-[A-Za-z][A-Za-z0-9_]+$")
FIND_EXPRESSION_STARTS = frozenset({"!", "(", ")", ","})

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
PUSH_VALUE_LONG_OPTS = (
    ("--rep", "--repo"),
    ("--pus", "--push-option"),
    ("--rece", "--receive-pack"),
    ("--e", "--exec"),
    ("--recu", "--recurse-submodules"),
)
GRAPHQL_QUERY_FIELD = re.compile(r"^(?:-[fF]=?|--(?:raw-)?field=)?query=(.*)$", re.DOTALL)
GRAPHQL_MUTATION = re.compile(r"\bmutation\b")
GRAPHQL_DELETE = re.compile(r"\bdelete[A-Z]")
ZERO_OBJECT_ID = re.compile(r"^(?:0{40}|0{64})$")
SSH_VALUE_OPTS = frozenset("BbcDEeFIiJLlmOoPpQRSWw")

ASK = "if it is really needed, ask Kevin to run it"


@dataclass(frozen=True)
class Denial:
    rule: str
    reason: str


def tokenize(command: str) -> list[str]:
    lexer = shlex.shlex(command.replace("\n", " ; "), posix=True, punctuation_chars=";&|()<>")
    lexer.whitespace_split = True
    return list(lexer)


def mark_literal(match: re.Match[str]) -> str:
    operator = match.group(1) or match.group(3)
    return LITERAL_OPERATORS.get(operator, match.group(0))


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


def chdir_option(head: str, argv: list[str]) -> tuple[str, int] | None:
    if head not in CHDIR_OPTS:
        return None
    letter, long_name, shortest_unique = CHDIR_OPTS[head]
    word, following = argv[0], argv[1] if len(argv) > 1 else ""
    name, equals, value = word.partition("=")
    if len(name) > len("--") and long_name.startswith(name):
        ambiguous = len(name) < len(shortest_unique)
        if equals:
            return (UNKNOWN_PATH if ambiguous else value), 1
        if not ambiguous:
            return following, 2
        return UNKNOWN_PATH, 2 if "/" in following or "$" in following else 1
    flags = short_flags(word)
    for index, flag in enumerate(flags):
        if flag == letter:
            attached = flags[index + 1 :]
            return (attached, 1) if attached else (following, 2)
        if f"-{flag}" in PREFIX_VALUE_OPTS[head]:
            return None
    return None


def skip_prefix_options(head: str, argv: list[str], chdirs: list[str] | None) -> list[str]:
    while argv and argv[0].startswith("-") and argv[0] != "-":
        chdir = chdir_option(head, argv)
        if chdir is None:
            argv = argv[2:] if argv[0] in PREFIX_VALUE_OPTS[head] else argv[1:]
            continue
        target, used = chdir
        argv = argv[used:]
        if chdirs is not None:
            chdirs.append(target)
    return argv


def strip_prefixes(argv: list[str], chdirs: list[str] | None = None) -> list[str]:
    while argv:
        head = basename(argv[0])
        if ASSIGNMENT.match(argv[0]):
            argv = argv[1:]
        elif head in PREFIX_VALUE_OPTS:
            argv = skip_prefix_options(head, argv[1:], chdirs)
            if head == "timeout" and argv:
                argv = argv[1:]
            if head == "xargs" and argv and basename(argv[0]) == "rm":
                return [*argv, "$XARGS"]
        else:
            break
    return argv


def command_words(argv: list[str], chdirs: list[str] | None = None) -> list[str]:
    return strip_prefixes(list(dropwhile(lambda word: word in SHELL_KEYWORDS, argv)), chdirs)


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


def cd_destination(target: str, base: str | None) -> str | None:
    if "$" in target or "`" in target or target.startswith(("~", "-", "+")):
        return None
    if target.startswith("/"):
        return posixpath.normpath(target)
    return posixpath.normpath(posixpath.join(base, target)) if base else None


def add_cd_destinations(argv: list[str], dirs: set[str | None]) -> None:
    words = command_words(argv)
    if not words or words[0] not in CD_COMMANDS:
        return
    _, targets = split_options(words[1:], frozenset())
    if not targets or len(dirs) > MAX_POSSIBLE_DIRS:
        dirs.add(None)
        return
    dirs.update([cd_destination(targets[0], base) for base in dirs])


def check_rm(args: list[str], dirs: set[str | None]) -> list[Denial]:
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
    outside = [t for t in targets if not all(under_tmp(t, cwd) for cwd in dirs)]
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


def long_option(word: str, shortest: str, full: str) -> bool:
    return word.startswith(shortest) and full.startswith(word)


def branch_name(refspec: str) -> str:
    return refspec.lstrip("+").split(":")[-1].removeprefix("refs/").removeprefix("heads/")


def push_destinations(words: list[str]) -> list[str]:
    return [branch_name(spec) for spec in words[1:]]


def prunes_unnamed(refspecs: list[str]) -> bool:
    return not refspecs or any("*" in spec or spec.lstrip("+") == ":" for spec in refspecs)


def takes_push_value(word: str) -> bool:
    return word == "-o" or any(long_option(word, shortest, full) for shortest, full in PUSH_VALUE_LONG_OPTS)


def pushes_every_branch(args: list[str]) -> bool:
    return any(long_option(word, "--al", "--all") or long_option(word, "--b", "--branches") for word in args)


def check_push_removal(words: list[str], delete: bool, mirror: bool, prune: bool) -> list[Denial]:
    if mirror:
        return [
            Denial(
                "push --mirror",
                "Refused: `git push --mirror` overwrites the remote and deletes every branch you do not have. "
                f"Push named branches with `git push origin BRANCH`; {ASK}.",
            )
        ]
    if prune and prunes_unnamed(words[1:]):
        return [
            Denial(
                "push --prune",
                "Refused: `git push --prune` without named branches deletes every remote branch you do not have. "
                f"Delete one merged branch with `git push origin --delete BRANCH`; {ASK}.",
            )
        ]
    removed = words if delete else [word for word in words if word.startswith(":")]
    if not any(branch_name(spec) in DEFAULT_BRANCHES for spec in removed):
        return []
    return [
        Denial(
            "delete default branch",
            f"Refused: deleting main or master on the remote. Delete only your own merged branch; {ASK}.",
        )
    ]


def split_push_args(args: list[str]) -> tuple[list[str], list[str]]:
    options: list[str] = []
    words: list[str] = []
    skip_next = False
    for word in args:
        if skip_next:
            skip_next = False
        elif takes_push_value(word):
            skip_next = True
        elif word.startswith("-"):
            options.append(word)
        else:
            words.append(word)
    return options, words


def is_lease_option(word: str) -> bool:
    name = word.partition("=")[0]
    return long_option(name, "--force-w", "--force-with-lease") or long_option(word, "--force-i", "--force-if-includes")


def check_push(args: list[str]) -> list[Denial]:
    options, words = split_push_args(args)
    lease = any(is_lease_option(word) for word in options)
    force = any(word == "--force" or "f" in short_flags(word) for word in options)
    delete = any("d" in short_flags(word) or long_option(word, "--de", "--delete") for word in options)
    mirror = any(long_option(word, "--m", "--mirror") for word in options)
    prune = any(long_option(word, "--pru", "--prune") for word in options)
    if force or any(word.startswith("+") for word in words[1:]):
        return [
            Denial(
                "push --force",
                "Refused: force push. Push normally; on your own non-default branch use "
                "`git push --force-with-lease origin BRANCH`; never rewrite main or master, ask Kevin.",
            )
        ]
    if prune and pushes_every_branch(options):
        words = words[:1]
    removal = check_push_removal(words, delete, mirror, prune)
    if removal or not lease:
        return removal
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


def forces_switch(args: list[str], new_branch_flags: str) -> bool:
    options = args[: args.index("--")] if "--" in args else args
    named_paths = "--" in args and bool(args[args.index("--") + 1 :])
    clusters = [re.split(f"[{new_branch_flags}]", short_flags(word))[0] for word in options]
    forced = any("f" in cluster for cluster in clusters) or any(long_option(word, "--f", "--force") for word in options)
    return forced and not named_paths


def forced_switch_denial(what: str) -> Denial:
    return Denial(
        "forced branch switch",
        f"Refused: `{what}` throws away uncommitted changes, other sessions' too. "
        f"Switch without forcing, or commit a WIP first; {ASK}.",
    )


def check_switch(args: list[str]) -> list[Denial]:
    if forces_switch(args, "cC") or any(long_option(word, "--di", "--discard-changes") for word in args):
        return [forced_switch_denial("git switch --force")]
    return []


def is_default_ref(ref: str) -> bool:
    return ref in {"HEAD", "@"} or (ref.startswith("refs/heads/") and branch_name(ref) in DEFAULT_BRANCHES)


def check_update_ref(args: list[str]) -> list[Denial]:
    if any(long_option(word, "--s", "--stdin") for word in args):
        return [
            Denial(
                "update-ref --stdin",
                "Refused: `git update-ref --stdin` can delete or move any branch from text the guard cannot read. "
                f"Change one ref with `git update-ref REF NEW OLD`; {ASK}.",
            )
        ]
    delete = any("d" in short_flags(word) for word in args) and any(is_default_ref(word) for word in args)
    _, values = split_options(args, frozenset({"-m"}))
    zeroed = len(values) > 1 and is_default_ref(values[0]) and bool(ZERO_OBJECT_ID.match(values[1]))
    if not (delete or zeroed):
        return []
    return [
        Denial(
            "delete default branch",
            "Refused: `git update-ref` with `-d` or an all-zero value on main, master or HEAD deletes the branch "
            f"and skips the merged check; {ASK}.",
        )
    ]


def gh_method(args: list[str]) -> set[str]:
    methods: set[str] = set()
    for word, following in zip(args, [*args[1:], ""], strict=False):
        match = GH_METHOD_FLAG.match(word)
        if match:
            methods.add((match.group(1) or following).upper())
    return methods


def deletes_by_mutation(query: str) -> bool:
    return bool(GRAPHQL_MUTATION.search(query) and GRAPHQL_DELETE.search(query))


def unsafe_graphql(args: list[str]) -> bool:
    if any(word.partition("=")[0] == "--input" for word in args):
        return True
    queries = [match.group(1) for match in map(GRAPHQL_QUERY_FIELD.match, args) if match]
    return any(query.startswith("@") or deletes_by_mutation(query) for query in queries)


def check_gh(args: list[str]) -> list[Denial]:
    if "api" in args and "graphql" in args and unsafe_graphql(args):
        return [
            Denial(
                "gh api graphql delete",
                "Refused: `gh api graphql` with a delete mutation, or a query from a file or stdin "
                "the guard cannot read. "
                f"Write a read or non-delete query inline with `-f query=...`; {ASK}.",
            )
        ]
    if "api" in args and "DELETE" in gh_method(args):
        reason = f"Refused: `gh api` with the DELETE method removes things on GitHub for good; {ASK}."
        return [Denial("gh api delete", reason)]
    if [word for word in args if not word.startswith("-")][:2] != ["repo", "delete"]:
        return []
    reason = f"Refused: `gh repo delete` removes the repository and its history for good; {ASK}."
    return [Denial("gh repo delete", reason)]


def check_checkout(args: list[str]) -> list[Denial]:
    if "--" in args:
        paths = args[args.index("--") + 1 :]
    else:
        paths = [word for word in args if not word.startswith("-") or word in WHOLE_TREE]
    if whole_tree(paths):
        return [discard_denial("git checkout")]
    if forces_switch(args, "bB"):
        return [forced_switch_denial("git checkout -f")]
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
    delete = "d" in flags or "D" in flags or any(long_option(word, "--d", "--delete") for word in args)
    forced = "D" in flags or (delete and ("f" in flags or any(long_option(word, "--forc", "--force") for word in args)))
    if forced:
        return [Denial("git branch -D", "Refused: `git branch -D`. Use `git branch -d` (merged only); if it refuses, ask Kevin.")]
    if delete and any(word in DEFAULT_BRANCHES for word in args):
        return [
            Denial(
                "delete default branch",
                f"Refused: deleting main or master. Delete only your own merged branch; {ASK}.",
            )
        ]
    return []


def has_force(args: list[str]) -> bool:
    return any(long_option(word, "--f", "--force") or "f" in short_flags(word) for word in args)


def check_reset(args: list[str]) -> list[Denial]:
    if not any(long_option(word, "--h", "--hard") for word in args):
        return []
    return [
        Denial(
            "reset --hard",
            "Refused: `git reset --hard` discards uncommitted work. Commit a WIP first, or move the branch with "
            f"`git reset --keep REF`, which refuses to drop changes; {ASK}.",
        )
    ]


def check_clean(args: list[str]) -> list[Denial]:
    if not has_force(args):
        return []
    return [
        Denial(
            "clean -f",
            "Refused: `git clean -f` deletes untracked files for good. Run `git clean -n` to list them "
            f"and remove named files; {ASK}.",
        )
    ]


def check_worktree(args: list[str]) -> list[Denial]:
    if args[:1] != ["remove"] or not has_force(args[1:]):
        return []
    return [
        Denial(
            "worktree remove --force",
            "Refused: `git worktree remove --force` deletes uncommitted work. Use `git worktree remove PATH`; "
            "if it refuses, ask Kevin.",
        )
    ]


GIT_CHECKS = {
    "push": check_push,
    "reset": check_reset,
    "clean": check_clean,
    "branch": check_branch,
    "stash": check_stash,
    "checkout": check_checkout,
    "restore": check_restore,
    "switch": check_switch,
    "update-ref": check_update_ref,
    "worktree": check_worktree,
}


def check_git(args: list[str]) -> list[Denial]:
    _, words = split_options(args, GIT_GLOBAL_VALUE_OPTS)
    if not words or words[0] not in GIT_CHECKS:
        return []
    return GIT_CHECKS[words[0]](words[1:])


PROGRAM_CHECKS = {"git": check_git, "gh": check_gh}


def ssh_remote(args: list[str]) -> str | None:
    i = 0
    while i < len(args) and args[i].startswith("-"):
        if len(args[i]) == 2 and args[i][1] in SSH_VALUE_OPTS:
            i += 1
        i += 1
    return " ".join(args[i + 1 :]) if i + 1 < len(args) else None


def find_roots(args: list[str]) -> list[str]:
    roots: list[str] = []
    i = 0
    while i < len(args):
        if FIND_PATH_FLAG.match(args[i]):
            roots += args[i + 1 : i + 2]
            i += 2
        elif args[i] == "-D":
            i += 2
        elif args[i] == "--" or args[i].startswith("-O") or FIND_FLAG_CLUSTER.match(args[i]):
            i += 1
        else:
            break
    while i < len(args) and not args[i].startswith("-") and args[i] not in FIND_EXPRESSION_STARTS:
        roots.append(args[i])
        i += 1
    if roots:
        return roots
    at_expression = i >= len(args) or args[i] in FIND_EXPRESSION_STARTS or FIND_PRIMARY.match(args[i])
    return ["."] if at_expression else [UNKNOWN_PATH]


def exec_command(words: list[str]) -> list[str]:
    inner: list[str] = []
    for word in words:
        if word in {";", "+"}:
            break
        inner.append(word)
    return inner


def has_delete_action(args: list[str]) -> bool:
    in_exec = False
    for word in args:
        if word in EXEC_ACTIONS:
            in_exec = True
        elif word in {";", "+"}:
            in_exec = False
        elif word == "-delete" and not in_exec:
            return True
    return False


def check_find_delete(args: list[str], dirs: set[str | None]) -> list[Denial]:
    if not has_delete_action(args):
        return []
    outside = [root for root in find_roots(args) if not all(under_tmp(root, cwd) for cwd in dirs)]
    if not outside:
        return []
    return [
        Denial(
            "find -delete",
            f"Refused: `find -delete` on {' '.join(outside)}, which is outside /tmp. "
            f"List the matches with `find` first, then delete named files with `rm FILE`; {ASK}.",
        )
    ]


def check_find_exec(args: list[str], dirs: set[str | None]) -> list[Denial]:
    denials: list[Denial] = []
    roots = find_roots(args)
    for i, word in enumerate(args):
        if word not in EXEC_ACTIONS:
            continue
        inner = exec_command(args[i + 1 :])
        run_dirs = set(dirs)
        if word in EXEC_IN_FOUND_DIR:
            run_dirs.update(cd_destination(root, base) for root in roots for base in dirs)
        commands = [inner]
        if any("{}" in part for part in inner):
            commands += [[part.replace("{}", root) for part in inner] for root in roots]
        for command in commands:
            denials += check_argv(command, run_dirs)[0]
    return denials


def check_argv(argv: list[str], dirs: set[str | None]) -> tuple[list[Denial], bool]:
    chdirs: list[str] = []
    argv = command_words(argv, chdirs)
    if not argv:
        return [], False
    for target in chdirs:
        dirs = dirs | {cd_destination(target, base) for base in dirs}
    head, rest = basename(argv[0]), argv[1:]
    uses_db = any(basename(word) in DB_CLIENTS for word in argv)
    if head in PROGRAM_CHECKS:
        return PROGRAM_CHECKS[head](rest), uses_db
    if head == "rm":
        return check_rm(rest, dirs), uses_db
    if head == "find":
        return check_find_delete(rest, dirs) + check_find_exec(rest, dirs), uses_db
    if head == "eval":
        return check_command(" ".join(rest), dirs)
    if head in SHELLS:
        opts, words = split_options(rest, frozenset({"-o", "-O"}))
        if any("c" in short_flags(o) for o in opts) and words:
            return check_command(words[0], set(dirs))
        return [], uses_db
    if head == "ssh":
        remote = ssh_remote(rest)
        return check_command(remote, {None}) if remote else ([], uses_db)
    return [], uses_db


def hide_substitutions(text: str) -> str:
    for inner in substitutions(text):
        text = text.replace(f"$({inner})", UNKNOWN_PATH)
    return text


def rewritten_segments(text: str) -> list[list[str]]:
    found: list[list[str]] = []
    for candidate in (hide_substitutions(text), text):
        marked = LITERAL_OPERATOR.sub(mark_literal, candidate)
        if marked == text:
            continue
        try:
            found += segments(tokenize(marked))
        except ValueError:
            continue
    return found


def check_rewritten_finds(text: str, dirs: set[str | None]) -> list[Denial]:
    denials: list[Denial] = []
    for seg in rewritten_segments(text):
        argv = [word.translate(OPERATORS_BY_MARK) for word in seg]
        words = command_words(argv)
        if words and basename(words[0]) == "find":
            denials += check_argv(argv, set(dirs))[0]
    return denials


def heredoc_dirs(line: str, dirs: set[str | None]) -> set[str | None]:
    chdirs: list[str] = []
    try:
        for seg in segments(tokenize(line)):
            command_words(seg, chdirs)
    except ValueError:
        return dirs | {None}
    return dirs | {cd_destination(target, base) for target in chdirs for base in dirs}


def heads(line: str) -> set[str]:
    try:
        argvs = [command_words(seg) for seg in segments(tokenize(line))]
    except ValueError:
        return set(SHELLS)
    return {basename(argv[0]) for argv in argvs if argv}


def check_command(command: str, dirs: set[str | None]) -> tuple[list[Denial], bool]:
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
    for argv in segments(tokens):
        add_cd_destinations(argv, dirs)
        found, db = check_argv(argv, dirs)
        denials += found
        uses_db = uses_db or db
    denials += check_rewritten_finds(text, dirs)
    for inner in substitutions(text):
        found, db = check_command(inner, set(dirs))
        denials += found
        uses_db = uses_db or db
    for intro, body in bodies:
        fed_to = heads(intro)
        if fed_to & (SHELLS | {"ssh"}):
            found, db = check_command(body, {None} if "ssh" in fed_to else heredoc_dirs(intro, dirs))
            denials += found
            uses_db = uses_db or db
    return denials, uses_db


def check(command: str, cwd: str | None = None) -> list[Denial]:
    denials, uses_db = check_command(command, {cwd})
    if uses_db and DROP_TABLE.search(command):
        denials.append(Denial("drop table", "Refused: `DROP TABLE` sent to a database client. If the table really must go, ask Kevin to run it."))
    return denials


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
