# Proposal: refuse commands that print a container's environment

AGENTCONFIG-43, 2026-12-16. This proposal is for Kevin's review. Nothing in `~/.claude/` or any live hook was changed. The hook and its tests are in the diff below. The diff is not committed, because this run may change documentation only.

## Why

On 16 December an agent ran `docker inspect` with a loose filter, and a bot token was printed into its session transcript. `docker exec ... env`, `docker exec ... printenv` and `docker compose config` can leak tokens the same way. The current PreToolUse (Bash) guard is a regex over the raw command text for destructive commands (see the README). It does not cover these commands.

## What the hook does

`hooks/container_env_guard.py` is a PreToolUse hook for Bash. It parses the command with `shlex` instead of matching the raw text. It splits the command on `;`, `&&`, `||`, `|`, `&`, parentheses and newlines, and drops redirections. Then it looks into the command each wrapper runs:

- `ssh [options] HOST command...`: the remote command is checked again, as the remote shell would see it.
- `sh -c` and `bash -lc '...'`: the string is checked again.
- `docker exec [options] CONTAINER command...` and `docker compose exec SERVICE command...`: the command is checked as one that runs inside a container.
- `sudo`, `command`, `exec`, `nohup`, `time`, `nice`, `timeout` and `VAR=value` prefixes are skipped.

It refuses:

| Command | Refused when | Safe command in the refusal |
|---|---|---|
| `docker inspect`, `docker container inspect`, `docker image inspect` | There is no `--format`/`-f`, or the format reaches the whole of `.Config` or `.Config.Env`, `{{json .}}`, `{{.}}` outside a `range`, or `--format json` | `docker inspect --format '{{range .Config.Env}}{{println (index (split . "=") 0)}}{{end}}' CONTAINER` |
| `env` (with no command to run) or `printenv` (with no name) | It runs inside `docker exec` or `docker compose exec`, also through `sh -c` | The same `docker inspect` names-only command. For compose, the container is `$(docker compose ps -q SERVICE)` |
| Reading `/proc/*/environ` | Inside a container or over ssh | As above |
| `env` or `printenv` as the ssh remote command | Always | `ssh HOST "awk 'BEGIN{for (k in ENVIRON) print k}'"` (the hook prints it in `shlex.quote` form) |
| `docker compose config`, `docker-compose config` | Unless `--services`, `--volumes`, `--quiet` or `-q` is given | `docker compose [the same -f/-p options] config --services` |

When the refused command went over ssh, the suggestion keeps the same `ssh` options and host, and the remote command is quoted with `shlex.quote`. A test checks that every suggestion parses back to the intended argv and passes the guard.

The refusal is a PreToolUse `permissionDecision: "deny"`. It names what was blocked and gives the safe command. Example:

```text
Refused: `env` inside a container prints its whole environment; an environment can hold tokens. To list variable names only, run: docker inspect --format '{{range .Config.Env}}{{println (index (split . "=") 0)}}{{end}}' web
```

The message only repeats the container, host and options from the command. It never runs anything and never reads the environment, so it cannot contain a value.

The hook allows other commands, for example `docker inspect --format '{{.State.Status}}' X`, `{{json .State}}`, `{{.Config.Image}}`, `docker exec X printenv PATH`, `docker ps`, a plain local `env`, and text such as `git commit -m 'docker inspect'`, where the words are inside one quoted argument.

### Tests

`hooks/tests/test_container_env_guard.py` uses `unittest` and the standard library only, like `hooks/tests/test_lint_on_write.py`. It has:

- A refused table with 31 commands: every acceptance case (`docker inspect X`, `docker exec X env`, `docker exec X printenv`, the same over ssh, quoted and unquoted), plus flags, redirections, pipes, `sh -c`, `/proc/1/environ`, compose and `sudo`.
- An allowed table with 19 commands, including `docker inspect --format '{{.State.Status}}' X` and both names-only forms, locally and over ssh.
- A check that every refusal's suggestion passes the guard and runs where the original command ran, on the same host.
- A test that runs the hook as a subprocess with a hook JSON payload and checks the deny output.
- A test that runs the awk names-only form with a one-variable environment. It checks that the output has the variable's name and not its placeholder value.

No test holds a secret. Containers, hosts and values are placeholders.

Result in this run (Python 3.11.2, Linux): `python3 -m unittest hooks/tests/test_container_env_guard.py`, 11 tests, OK. I applied the diff with `git apply` to a clean checkout and ran the tests again: OK.

**Not verified here:** this container has no Docker. The names-only `docker inspect` template uses Docker's template functions `split`, `index` and `println`. It has not been run against a real Docker daemon. Please check it once on Jonas before relying on it: `docker inspect --format '{{range .Config.Env}}{{println (index (split . "=") 0)}}{{end}}' SOME_CONTAINER` should print one variable name per line and nothing else. The awk form was run in this test, but not on Jonas or macOS.

## Limits and open questions

- **Local `env` and `printenv` are allowed.** The ticket is about a container's environment. Refusing bare `env` on the Mac too would be a one-line change. Kevin to decide.
- **`printenv NAME` and `docker exec X printenv NAME` are allowed.** They print one value, which can itself be a token. The ticket covers the whole environment only. Kevin to decide.
- **Not covered:** `export -p`, `set` or `declare -x` inside a container, `docker exec X sh` used interactively, `jq` filters over `docker inspect` (refused anyway, because the inspect has no format), and nested `ssh a ssh b` (the suggestion uses only the inner host).
- **The names-only inspect form lists the variables set on the container's config** (image `ENV`, `-e`, `env_file`). It does not list variables an entrypoint exports at runtime. The awk form run through `docker exec` lists those, but it needs `awk` in the image.
- **Relation to AGENTCONFIG-12** (the parsed, tested rewrite of the destructive-command guard): that script is not in this repository, so this hook is a separate PreToolUse hook. It exposes `check(command)`, so AGENTCONFIG-12 can import it into one guard later.

## Install (Kevin)

The diff below adds two new files to this repository. Apply it from the repository root, for example by copying the block into `guard.diff` and running `git apply guard.diff`. Then run `python3 -m unittest hooks/tests/test_container_env_guard.py`.

**The one install step:** in `~/.claude/settings.json`, add this hook to the PreToolUse `Bash` hooks, next to the existing guard:

```json
{ "type": "command", "command": "python3 /Users/kevingeng/code/kegclaude/hooks/container_env_guard.py" }
```

Afterwards, regenerate the README environment block with `python3 scripts/render_env_reference.py`, as the README says.

## The diff

```diff
diff --git a/hooks/container_env_guard.py b/hooks/container_env_guard.py
new file mode 100644
index 0000000..f28db89
--- /dev/null
+++ b/hooks/container_env_guard.py
@@ -0,0 +1,311 @@
+#!/usr/bin/env python3
+"""PreToolUse hook for Bash: refuse commands that print a container's whole environment.
+
+A container's environment often holds tokens. `docker inspect X`, `docker exec X env`,
+`docker exec X printenv` and `docker compose config` print all of it into the agent's transcript.
+This hook parses the command (shlex, not a regex over raw text), follows `ssh HOST ...`,
+`sh -c '...'`, `docker exec` and `docker compose exec` into the command they run, and denies the
+call with a reason that names a safe command printing variable names only.
+
+Allowed: `docker inspect` with a `--format` that does not reach `.Config` or `.Config.Env` as a
+whole (for example `{{.State.Status}}`), the names-only template in NAMES_ONLY_FORMAT, and
+`docker compose config` with `--services`, `--volumes` or `--quiet`.
+
+Install (Kevin's step, not done by this repo): add a PreToolUse Bash hook in ~/.claude/settings.json
+with the command `python3 /Users/kevingeng/code/kegclaude/hooks/container_env_guard.py`.
+Standard library only. An unreadable payload prints nothing and exits 0.
+"""
+
+from __future__ import annotations
+
+import json
+import re
+import shlex
+import sys
+from dataclasses import dataclass, field
+
+NAMES_ONLY_FORMAT = '{{range .Config.Env}}{{println (index (split . "=") 0)}}{{end}}'
+NAMES_ONLY_AWK = "awk 'BEGIN{for (k in ENVIRON) print k}'"
+SEPARATORS = frozenset({";", "&&", "||", "|", "&", "|&", ";;", "(", ")"})
+REDIRECTS = frozenset({">", ">>", "<", "<<", ">&", "<&", "&>", ">|"})
+SHELLS = frozenset({"sh", "bash", "zsh", "dash", "ash", "ksh"})
+PREFIX_COMMANDS = frozenset({"sudo", "command", "exec", "nohup", "time", "nice"})
+DOCKER_GLOBAL_VALUE_OPTS = frozenset(
+    {"-H", "--host", "-c", "--context", "--config", "-l", "--log-level", "--tlscacert", "--tlscert", "--tlskey"}
+)
+COMPOSE_VALUE_OPTS = frozenset(
+    {"-f", "--file", "-p", "--project-name", "--env-file", "--profile", "--project-directory", "--ansi", "--progress", "--parallel"}
+)
+EXEC_VALUE_OPTS = frozenset({"-e", "--env", "--env-file", "-u", "--user", "-w", "--workdir", "--detach-keys", "--index"})
+INSPECT_VALUE_OPTS = frozenset({"--type"})
+COMPOSE_CONFIG_SAFE_FLAGS = frozenset({"--services", "--volumes", "--quiet", "-q"})
+SSH_VALUE_OPTS = frozenset("BbcDEeFIiJLlmOoPpQRSWw")
+ENV_VALUE_OPTS = frozenset({"-u", "--unset", "-C", "--chdir", "-S", "--split-string"})
+WHOLE_CONFIG = re.compile(r"\.Config(?:\.Env)?(?![\w.])")
+ROOT_JSON = re.compile(r"\{\{-?\s*json\s+\$?\.\s*-?\}\}")
+ROOT_DOT = re.compile(r"\{\{-?\s*\$?\.\s*-?\}\}")
+PROC_ENVIRON = re.compile(r"/proc/[^/\s]+/environ")
+ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
+RAW_FALLBACK = re.compile(r"docker|printenv|\benv\b|/environ")
+
+LOCAL, REMOTE, CONTAINER = "local", "remote", "container"
+
+
+@dataclass(frozen=True)
+class Context:
+    """Where a command runs and how to wrap a suggested command so it runs in the same place."""
+
+    where: str = LOCAL
+    ssh_prefix: tuple[str, ...] = ()
+    container: str | None = None
+    compose_service: str | None = None
+
+    def wrap(self, command: str) -> str:
+        return f"{shlex.join(self.ssh_prefix)} {shlex.quote(command)}" if self.ssh_prefix else command
+
+
+@dataclass
+class Refusal:
+    what: str
+    safe: str
+    label: str = "To list variable names only, run"
+
+
+@dataclass
+class Scan:
+    refusals: list[Refusal] = field(default_factory=list)
+
+
+def names_only_inspect(container: str) -> str:
+    return f"docker inspect --format {shlex.quote(NAMES_ONLY_FORMAT)} {shlex.quote(container)}"
+
+
+def safe_for_container(ctx: Context) -> str:
+    if ctx.compose_service is not None:
+        target = f"$(docker compose ps -q {shlex.quote(ctx.compose_service)})"
+        return ctx.wrap(f"docker inspect --format {shlex.quote(NAMES_ONLY_FORMAT)} {target}")
+    return ctx.wrap(names_only_inspect(ctx.container or "CONTAINER"))
+
+
+def tokenize(command: str) -> list[str]:
+    lexer = shlex.shlex(command.replace("\n", " ; "), posix=True, punctuation_chars=True)
+    lexer.whitespace_split = True
+    return list(lexer)
+
+
+def segments(tokens: list[str]) -> list[list[str]]:
+    """Split on control operators and drop redirections with their targets."""
+    out: list[list[str]] = [[]]
+    skip_next = False
+    for token in tokens:
+        if skip_next:
+            skip_next = False
+            continue
+        if token in SEPARATORS:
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
+def strip_prefixes(argv: list[str]) -> list[str]:
+    while argv:
+        head = basename(argv[0])
+        if ASSIGNMENT.match(argv[0]):
+            argv = argv[1:]
+        elif head in PREFIX_COMMANDS:
+            argv = argv[1:]
+            while argv and argv[0].startswith("-"):
+                argv = argv[1:]
+        elif head == "timeout":
+            argv = argv[1:]
+            while argv and argv[0].startswith("-"):
+                argv = argv[1:]
+            argv = argv[1:]
+        else:
+            break
+    return argv
+
+
+def split_options(args: list[str], value_opts: frozenset[str]) -> tuple[list[tuple[str, str | None]], list[str]]:
+    """Read leading options; return (option, value) pairs and the remaining words."""
+    opts: list[tuple[str, str | None]] = []
+    i = 0
+    while i < len(args) and args[i].startswith("-") and args[i] != "-":
+        word = args[i]
+        if word == "--":
+            i += 1
+            break
+        name, eq, inline = word.partition("=")
+        if eq:
+            opts.append((name, inline))
+        elif word in value_opts and i + 1 < len(args):
+            opts.append((word, args[i + 1]))
+            i += 1
+        elif not word.startswith("--") and len(word) > 2 and word[:2] in value_opts:
+            opts.append((word[:2], word[2:]))
+        else:
+            opts.append((word, None))
+        i += 1
+    return opts, args[i:]
+
+
+def safe_format(template: str) -> bool:
+    text = template.strip()
+    if text == NAMES_ONLY_FORMAT:
+        return True
+    if text in {"json", "{{json .}}"} or WHOLE_CONFIG.search(text) or ROOT_JSON.search(text):
+        return False
+    return not ("range" not in text and ROOT_DOT.search(text))
+
+
+def scan_argv(argv: list[str], ctx: Context, scan: Scan) -> None:
+    argv = strip_prefixes(argv)
+    if not argv:
+        return
+    head, rest = basename(argv[0]), argv[1:]
+    if head == "docker":
+        scan_docker(rest, ctx, scan)
+    elif head == "docker-compose":
+        scan_compose(rest, ctx, scan)
+    elif head == "ssh":
+        scan_ssh(rest, ctx, scan)
+    elif head in SHELLS:
+        opts, words = split_options(rest, frozenset())
+        if any(name.startswith("-") and not name.startswith("--") and "c" in name for name, _ in opts) and words:
+            scan_command(words[0], ctx, scan)
+    elif head == "env":
+        _, words = split_options(rest, ENV_VALUE_OPTS)
+        while words and ASSIGNMENT.match(words[0]):
+            words = words[1:]
+        if words:
+            scan_argv(words, ctx, scan)
+        elif ctx.where != LOCAL:
+            refuse_whole_env("env", ctx, scan)
+    elif head == "printenv":
+        _, words = split_options(rest, frozenset())
+        if not words and ctx.where != LOCAL:
+            refuse_whole_env("printenv", ctx, scan)
+    if ctx.where != LOCAL and any(PROC_ENVIRON.search(word) for word in rest):
+        refuse_whole_env("a /proc/*/environ read", ctx, scan)
+
+
+def refuse_whole_env(what: str, ctx: Context, scan: Scan) -> None:
+    if ctx.where == CONTAINER:
+        scan.refusals.append(Refusal(f"`{what}` inside a container prints its whole environment", safe_for_container(ctx)))
+    else:
+        scan.refusals.append(Refusal(f"`{what}` over ssh prints the remote shell's whole environment", ctx.wrap(NAMES_ONLY_AWK)))
+
+
+def scan_command(command: str, ctx: Context, scan: Scan) -> None:
+    try:
+        tokens = tokenize(command)
+    except ValueError:
+        if RAW_FALLBACK.search(command):
+            scan.refusals.append(Refusal("the command could not be parsed and mentions docker or the environment", ctx.wrap(NAMES_ONLY_AWK)))
+        return
+    for seg in segments(tokens):
+        scan_argv(seg, ctx, scan)
+
+
+def scan_ssh(args: list[str], ctx: Context, scan: Scan) -> None:
+    i = 0
+    while i < len(args) and args[i].startswith("-"):
+        word = args[i]
+        if len(word) == 2 and word[1] in SSH_VALUE_OPTS:
+            i += 1
+        i += 1
+    if i + 1 >= len(args):
+        return
+    host, remote = args[i], args[i + 1 :]
+    prefix = tuple(["ssh", *args[:i], host])
+    scan_command(" ".join(remote), Context(REMOTE, prefix), scan)
+
+
+def scan_docker(args: list[str], ctx: Context, scan: Scan) -> None:
+    _, words = split_options(args, DOCKER_GLOBAL_VALUE_OPTS)
+    if not words:
+        return
+    sub, rest = words[0], words[1:]
+    if sub in {"container", "image"} and rest:
+        sub, rest = rest[0], rest[1:]
+    if sub == "compose":
+        scan_compose(rest, ctx, scan)
+    elif sub == "inspect":
+        scan_inspect(rest, ctx, scan)
+    elif sub == "exec":
+        _, words = split_options(rest, EXEC_VALUE_OPTS)
+        if len(words) >= 2:
+            scan_argv(words[1:], Context(CONTAINER, ctx.ssh_prefix, container=words[0]), scan)
+
+
+def scan_inspect(args: list[str], ctx: Context, scan: Scan) -> None:
+    opts, targets = split_options(args, INSPECT_VALUE_OPTS | {"-f", "--format"})
+    formats = [value for name, value in opts if name in {"-f", "--format"} and value is not None]
+    if formats and safe_format(formats[-1]):
+        return
+    target = targets[0] if targets else "CONTAINER"
+    scan.refusals.append(
+        Refusal("`docker inspect` without a narrow --format prints the container's environment", ctx.wrap(names_only_inspect(target)))
+    )
+
+
+def scan_compose(args: list[str], ctx: Context, scan: Scan) -> None:
+    _, words = split_options(args, COMPOSE_VALUE_OPTS)
+    if not words:
+        return
+    project_opts = args[: len(args) - len(words)]
+    sub, rest = words[0], words[1:]
+    if sub == "config":
+        opts, _ = split_options(rest, frozenset({"-o", "--output", "--format", "--hash"}))
+        if not any(name in COMPOSE_CONFIG_SAFE_FLAGS for name, _ in opts):
+            services = shlex.join(["docker", "compose", *project_opts, "config", "--services"])
+            scan.refusals.append(
+                Refusal(
+                    "`docker compose config` prints every resolved environment value",
+                    ctx.wrap(services),
+                    "To list the services without any values, run",
+                )
+            )
+    elif sub == "exec":
+        _, words = split_options(rest, EXEC_VALUE_OPTS)
+        if len(words) >= 2:
+            scan_argv(words[1:], Context(CONTAINER, ctx.ssh_prefix, compose_service=words[0]), scan)
+
+
+def check(command: str) -> list[Refusal]:
+    scan = Scan()
+    scan_command(command, Context(), scan)
+    return scan.refusals
+
+
+def deny_message(refusals: list[Refusal]) -> str:
+    first = refusals[0]
+    return f"Refused: {first.what}; an environment can hold tokens. {first.label}: {first.safe}"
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
+    refusals = check(command)
+    if refusals:
+        decision = {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": deny_message(refusals)}
+        print(json.dumps({"hookSpecificOutput": decision}))
+    return 0
+
+
+if __name__ == "__main__":
+    sys.exit(main())
diff --git a/hooks/tests/test_container_env_guard.py b/hooks/tests/test_container_env_guard.py
new file mode 100644
index 0000000..87fdcef
--- /dev/null
+++ b/hooks/tests/test_container_env_guard.py
@@ -0,0 +1,148 @@
+"""container_env_guard.py: table of refused and allowed commands, the deny payload, and safe suggestions.
+
+No test holds a secret value: container names and hosts are placeholders, and the environment the
+names-only awk form runs in is never printed.
+"""
+
+from __future__ import annotations
+
+import json
+import shlex
+import subprocess
+import sys
+import unittest
+from pathlib import Path
+
+sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
+
+import container_env_guard as guard  # noqa: E402
+
+HOOK = Path(__file__).resolve().parent.parent / "container_env_guard.py"
+NAMES = shlex.quote(guard.NAMES_ONLY_FORMAT)
+
+REFUSED = [
+    "docker inspect web",
+    "docker container inspect web",
+    "docker image inspect app:latest",
+    "docker inspect --format '{{json .}}' web",
+    "docker inspect --format '{{json .Config}}' web",
+    "docker inspect -f '{{.Config.Env}}' web",
+    "docker inspect --format='{{range .Config.Env}}{{println .}}{{end}}' web",
+    "docker inspect web | jq '.[0].State'",
+    "docker inspect web > /tmp/out.json",
+    "docker exec web env",
+    "docker exec -it web env",
+    "docker exec -u root web printenv",
+    "docker exec web printenv 2>/dev/null",
+    "docker exec web sh -c 'env | sort'",
+    "docker exec web cat /proc/1/environ",
+    "docker exec web env -0",
+    "docker compose exec api env",
+    "docker compose config",
+    "docker-compose config",
+    "sudo docker inspect web",
+    "cd /srv && docker exec web env",
+    "ssh jonas docker inspect web",
+    "ssh jonas 'docker inspect web'",
+    "ssh jonas docker exec web env",
+    "ssh jonas 'docker exec web env'",
+    "ssh jonas docker exec web printenv",
+    "ssh -p 2222 root@jonas 'docker exec -it web printenv'",
+    "ssh jonas \"bash -lc 'docker exec web env'\"",
+    "ssh jonas env",
+    "ssh jonas printenv",
+    "ssh jonas 'docker compose -f /srv/app/compose.yml config'",
+]
+
+ALLOWED = [
+    "docker inspect --format '{{.State.Status}}' web",
+    "docker inspect -f '{{.State.Health.Status}}' web",
+    "docker inspect --format '{{.Config.Image}}' web",
+    "docker inspect --format '{{json .State}}' web",
+    f"docker inspect --format {NAMES} web",
+    f"ssh jonas {shlex.quote(f'docker inspect --format {NAMES} web')}",
+    "docker exec web awk 'BEGIN{for (k in ENVIRON) print k}'",
+    "ssh jonas \"awk 'BEGIN{for (k in ENVIRON) print k}'\"",
+    "docker exec web printenv PATH",
+    "docker exec web env FOO=1 ls",
+    "docker exec web ls /app",
+    "docker ps --format '{{.Names}}'",
+    "docker compose config --services",
+    "docker compose config --quiet",
+    "env",
+    "printenv HOME",
+    "git commit -m 'block docker inspect and docker exec env'",
+    "grep -rn 'docker inspect' docs/",
+    "ssh jonas uptime",
+]
+
+
+def run_hook(command: str) -> subprocess.CompletedProcess[str]:
+    payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})
+    return subprocess.run([sys.executable, str(HOOK)], input=payload, capture_output=True, text=True, check=False)
+
+
+class TableTest(unittest.TestCase):
+    def test_refused(self) -> None:
+        for command in REFUSED:
+            with self.subTest(command=command):
+                self.assertTrue(guard.check(command), "should be refused")
+
+    def test_allowed(self) -> None:
+        for command in ALLOWED:
+            with self.subTest(command=command):
+                self.assertEqual(guard.check(command), [], "should be allowed")
+
+    def test_every_suggestion_passes_the_guard_and_runs_in_the_same_place(self) -> None:
+        for command in REFUSED:
+            with self.subTest(command=command):
+                safe = guard.check(command)[0].safe
+                self.assertEqual(guard.check(safe), [], f"suggestion is itself refused: {safe}")
+                self.assertEqual(safe.startswith("ssh "), command.startswith("ssh "))
+
+
+class SuggestionTest(unittest.TestCase):
+    def test_inspect_suggestion_names_the_container(self) -> None:
+        self.assertEqual(guard.check("docker exec -it web env")[0].safe, f"docker inspect --format {NAMES} web")
+
+    def test_ssh_suggestion_keeps_host_and_options(self) -> None:
+        safe = guard.check("ssh -p 2222 root@jonas 'docker exec web env'")[0].safe
+        self.assertEqual(shlex.split(safe)[:4], ["ssh", "-p", "2222", "root@jonas"])
+        self.assertEqual(shlex.split(shlex.split(safe)[4]), ["docker", "inspect", "--format", guard.NAMES_ONLY_FORMAT, "web"])
+
+    def test_compose_config_suggestion_keeps_the_project_file(self) -> None:
+        refusal = guard.check("ssh jonas 'docker compose -f /srv/app/compose.yml config'")[0]
+        self.assertEqual(shlex.split(shlex.split(refusal.safe)[2]), ["docker", "compose", "-f", "/srv/app/compose.yml", "config", "--services"])
+        self.assertIn("without any values", guard.deny_message([refusal]))
+
+    def test_compose_suggestion_resolves_the_service(self) -> None:
+        self.assertIn("$(docker compose ps -q api)", guard.check("docker compose exec api env")[0].safe)
+
+    def test_awk_names_only_form_prints_names_without_values(self) -> None:
+        argv = shlex.split(guard.NAMES_ONLY_AWK)
+        result = subprocess.run(argv, capture_output=True, text=True, check=True, env={"GUARD_TEST_NAME": "placeholder"})
+        self.assertIn("GUARD_TEST_NAME", result.stdout.split())
+        self.assertNotIn("placeholder", result.stdout)
+
+
+class HookTest(unittest.TestCase):
+    def test_refusal_is_a_pretooluse_deny_with_the_safe_command(self) -> None:
+        result = run_hook("ssh jonas docker exec web env")
+        self.assertEqual(result.returncode, 0)
+        output = json.loads(result.stdout)["hookSpecificOutput"]
+        self.assertEqual(output["hookEventName"], "PreToolUse")
+        self.assertEqual(output["permissionDecision"], "deny")
+        self.assertIn("variable names only", output["permissionDecisionReason"])
+        self.assertIn(guard.check("ssh jonas docker exec web env")[0].safe, output["permissionDecisionReason"])
+
+    def test_allowed_command_prints_nothing(self) -> None:
+        result = run_hook("docker inspect --format '{{.State.Status}}' web")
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
