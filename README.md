# kegclaude

Kevin's Claude Code harness — personal AI workspace config, scripts, and documentation.

All the live config lives in `~/.claude/`. This repo documents what's set up, why, and how to recreate it, and holds the pieces `~/.claude` links to (`tools.md`, `conventions.md`), the `lint-on-write` hook and slopkit, the lint kit every repo vendors.

The symlinks point at `~/code/kegclaude`, so that checkout must stay on `main`: a feature branch there changes what every session loads.

---

## `~/code` Workspace Router

The routing guide for agents started from `~/code` (project map, Workbench, Keg, release rules) is homelab-specific, so it lives in the wiki repo as `~/code/wiki/workspace-router.md`, not here. `~/code/CLAUDE.md` and `~/code/AGENTS.md` are symlinks to it:

```bash
cd ~/code
ln -sfn wiki/workspace-router.md AGENTS.md
ln -sfn wiki/workspace-router.md CLAUDE.md
```

This repo keeps only Kevin's personal harness: global instructions (`tools.md`, `conventions.md`), hooks, the status line and slopkit.

---

## Status Line

Custom status line shown at bottom-left of the Claude Code input box.

**Script:** `~/.claude/statusline.sh`
**Config:** `~/.claude/settings.json` → `statusLine.command`

### Output format

```
opus-5-5 | main | Concise | [███░░░] 50% | 12.3k/1.2k/45.6k/8.9k | 5h:13% | wk:20%
```

| Segment | Source | Notes |
|---|---|---|
| Model name | `model.display_name`, else `model.id` | Strips `claude-` and a trailing effort label |
| Git branch | `workspace.current_dir` + `git symbolic-ref` | Hidden when not a git repo |
| Agent/style | `agent.name` or `output_style.name` | Hidden when value is "default" |
| Context bar | `context_window.used_percentage` | 6-block `█░` bar + percentage |
| Tokens | `total_input_tokens` / `total_output_tokens` / `total_cache_read_tokens` / `total_cache_write_tokens` | Format: `in/out/cache-read/cache-write` |
| 5h rate limit | `rate_limits.five_hour.used_percentage` | Claude.ai subscribers only |
| Weekly rate limit | `rate_limits.seven_day.used_percentage` | Claude.ai subscribers only |

The same script also reads the quota fields other harnesses send (`quota` / `quota_buckets`) and shows them in the same `5h:` / `wk:` form.

### What's not available

The interactive permission mode (auto/plan/bypassPermissions) is not in the status line JSON — it's a UI-layer state that CC doesn't expose to the command. Closest proxy is `output_style.name`.

---

## Why the hooks and plugins are set up this way

The tables of hooks, plugins, skills and settings are generated (see "Environment reference" below), so they cannot drift. This section keeps only the reasons.

- **Stop and UserPromptSubmit hooks:** a sound and an orange terminal tab say Claude is done and waiting; submitting a prompt resets the tab colour, which means Claude is working.
- **PreToolUse (Bash) guard:** a regex over the raw command text denies destructive commands and asks Kevin to run them by hand. It also denies `git branch -d`, which the worktree-cleanup rule needs, and text that only mentions a pattern (a search for `git branch -d` was denied on 2026-12-09). Its replacement, [hooks/bash_guard.py](hooks/bash_guard.py), with table-driven tests in [hooks/tests/test_bash_guard.py](hooks/tests/test_bash_guard.py) (`python3 -m unittest hooks.tests.test_bash_guard`), checks each command's argv instead, allows `git branch -d`, adds `git stash`, whole-tree `checkout`/`restore`, forced `checkout`/`switch`, `worktree remove --force`, `push --mirror`, `push --prune` without named branches, deleting main or master, `update-ref --stdin`, `gh api` DELETE calls and GraphQL delete mutations, `find -delete` outside /tmp and `gh repo delete`, and says in each refusal what to run instead. The design is in [docs/bash-guard-proposal.md](docs/bash-guard-proposal.md) (AGENTCONFIG-12). `settings.json` runs it as the PreToolUse Bash hook. It misses commands hidden after a comment, a shell keyword or a glued `);`; a tested fix is proposed in [docs/bash-guard-hidden-commands-proposal.md](docs/bash-guard-hidden-commands-proposal.md) (AGENTCONFIG-57) and is not installed yet. A second parsed guard, which refuses commands that print a container's whole environment (`docker inspect`, `docker exec X env`, over ssh too), is proposed in [docs/container-env-guard-proposal.md](docs/container-env-guard-proposal.md) and is not installed yet. The second Bash hook is an async audit log at `~/.claude/bash-history.log`.
- **UserPromptSubmit (not enabled):** [hooks/detect_correction.py](hooks/detect_correction.py) reads each prompt and, when it matches correction wording, adds context telling Claude to run the correction-to-check skill. It never blocks, files nothing and sends no prompt text anywhere. It is not in `settings.json` yet; enabling it is Kevin's edit. Tests: `python3 -m unittest hooks.tests.test_detect_correction`.
- **PostToolUse (Write|Edit):** `lint-on-write`, a Rust binary built from `hooks/lint-on-write-rs/` and installed at `~/.cargo/bin/lint-on-write`. It formats JS/TS files with `biome`, runs `shellcheck -f gcc` on written shell scripts and returns findings to the agent; it never blocks on an error. Rebuild after changing it: `cargo install --path hooks/lint-on-write-rs`. `hooks/lint_on_write.py` is the earlier Python version, kept as the reference its tests describe.
- **PreCompact:** reminds Claude to keep task state, open questions, file paths in progress and key decisions.
- **Plugins and connectors:** [startup-context-audit.md](startup-context-audit.md) measures what each new chat loads (about 88k tokens on 2026-12-14) and lists what to trim. Kevin turned off on 2026-12-14: feature-dev, Notion, computer use, Chrome connectors, iOS Simulator, Desktop Commander, the engineering, design and cowork-plugin-management plugins, and inline visuals. Connector and app-plugin switches live in the desktop app's Settings, not in `settings.json`.

## Model choice

Never Sonnet. Use Opus 5.5 at medium effort, or Haiku 5.5 with the effort the task needs (low for chat and triage). Fable only when Kevin names it. This applies to the harness, subagents, Bullpen runs and the bots.

<!-- generated:env:start -->
## Environment reference (generated)

Generated from `~/.claude/settings.json` and `~/.claude/skills/*/SKILL.md` by
`python3 scripts/render_env_reference.py`. Do not edit between the markers; change the
environment, then regenerate. `--check` fails when this block is stale.

### Settings

| Setting | Value |
|---|---|
| `agentPushNotifEnabled` | `true` |
| `alwaysThinkingEnabled` | `true` |
| `autoCompactWindow` | `400000` |
| `effortLevel` | `"high"` |
| `inputNeededNotifEnabled` | `true` |
| `model` | `"opus"` |
| `outputStyle` | `"Concise"` |
| `skipAutoPermissionPrompt` | `true` |
| `skipDangerousModePermissionPrompt` | `true` |
| `voiceEnabled` | `true` |

### Status line

Command: `bash ~/.claude/statusline.sh`

### Plugins

| Plugin | State |
|---|---|
| `security-guidance@claude-plugins-official` | enabled |
| `typescript-lsp@claude-plugins-official` | enabled |

### Hooks

| Event | Matcher | Command |
|---|---|---|
| Notification | any | `"/Users/kevingeng/.config/iterm2/it2" handle-agent-hook` |
| PermissionRequest | any | `"/Users/kevingeng/.config/iterm2/it2" handle-agent-hook` |
| PostToolUse | `Write\|Edit` | `/Users/kevingeng/.cargo/bin/lint-on-write` |
| PostToolUse | any | `"/Users/kevingeng/.config/iterm2/it2" handle-agent-hook` |
| PreCompact | any | `echo '{"systemMessage": "Before compacting: preserve current task state, open questions, file paths in progress, and key decisions."}'` |
| PreToolUse | `Bash` | `python3 /Users/kevingeng/code/kegclaude/hooks/bash_guard.py` |
| PreToolUse | `Bash` | `jq -r '"[" + (now \| strftime("%H:%M:%S")) + "] " + (.tool_input.command // "")' >> ~/.claude/bash-history.log 2>/dev/null \|\| true` |
| PreToolUse | any | `"/Users/kevingeng/.config/iterm2/it2" handle-agent-hook` |
| PreToolUse | `Bash\|Monitor\|mcp__terminal__run_in_terminal` | `python3 /Users/kevingeng/.claude/hooks/jonas/jonas_ssh_guard.py` |
| SessionEnd | any | `"/Users/kevingeng/.config/iterm2/it2" handle-agent-hook` |
| SessionStart | any | `"/Users/kevingeng/.config/iterm2/it2" handle-agent-hook` |
| Stop | any | `afplay -v 0.5 /System/Library/Sounds/Purr.aiff` |
| Stop | any | `printf "\033]6;1;bg;red;brightness;255\a\033]6;1;bg;green;brightness;128\a\033]6;1;bg;blue;brightness;0\a" > /dev/tty 2>/dev/null \|\| true` |
| Stop | any | `"/Users/kevingeng/.config/iterm2/it2" handle-agent-hook` |
| StopFailure | any | `"/Users/kevingeng/.config/iterm2/it2" handle-agent-hook` |
| SubagentStop | any | `"/Users/kevingeng/.config/iterm2/it2" handle-agent-hook` |
| UserPromptSubmit | any | `printf "\033]6;1;bg;*;default\a" > /dev/tty 2>/dev/null \|\| true` |
| UserPromptSubmit | any | `"/Users/kevingeng/.config/iterm2/it2" handle-agent-hook` |

### MCP servers in settings.json

none configured in settings.json

### Skills (`~/.claude/skills/`)

| Skill | Description |
|---|---|
| `clean-up` | Clear out what finished work leaves behind in this project - merged branches, old worktrees, leftover processes, temporary files, stale pull requests - without losing unfinished work. Use when Kevin says "clean up", "... |
| `deslopify` | Review copy for AI-sounding writing. Use only when the user says "deslopify". |
| `hello-im-back` | Catch Kevin up after time away - progress, important things, then a list of what you need from Kevin. Use when Kevin says "hello im back", "im back", "good morning" or asks what happened while they were away. |
| `icm-architect` | Design a process, idea or body of knowledge into an ICM (Interpretable Context Methodology) workspace, where folder structure is the agent architecture, or restructure an existing folder, repo or vault into one. Use f... |
| `im-going-to-bed` | Set up and run unattended overnight work - ask Kevin for everything needed up front, print a short plan, then work autonomously until morning. Use when Kevin says "im going to bed", "going to sleep", "work overnight"... |
| `loose-ends` | Go through every unresolved thread in this project, resolve the ones that are done, and bring anything that fell through the cracks to Kevin one at a time. Use when Kevin says "loose ends", "go through the threads", "... |
<!-- generated:env:end -->

## Global Context (`~/.claude/CLAUDE.md`)

A global `CLAUDE.md` is loaded by Claude Code in every session, regardless of project. It imports `tools.md` and `conventions.md`.

**How propagation works:**

```
~/.claude/CLAUDE.md  →  @tools.md       →  ~/.claude/tools.md (symlink)       →  kegclaude/tools.md
                    →  @conventions.md  →  ~/.claude/conventions.md (symlink)  →  kegclaude/conventions.md
```

Edit either source file in kegclaude and every future session picks it up automatically.

`conventions.md` includes the shared testing rules (behaviour via public interfaces, no duplicate or trivial tests, table-driven cases, named regression tests, tests that fail without their change, and a suite-size check when adding many tests), so they apply to every Claude Code session and project.

The shared test-value rules for authors and reviewers are in [docs/test-value-rules.md](docs/test-value-rules.md): each new test names a failure no existing test catches, a cited existing test or a stated no-test reason is accepted, unique contract, security and regression tests are kept, there are no test quotas, and a temporary suite ceiling must name its exit. The `conventions.md` `Tests` line points to it for Claude, and the base Code Review Rules carry it to Codex and other reviewers through each repo's `AGENTS.md`.

`conventions.md` opens with the rule that Kevin makes decisions and never reviews code: agents ask only about what Kevin gets, who can see it, what it costs or what can't be undone, in plain words and combined into one question. It replaced the earlier opening line that Kevin does not actively review generated code.

`conventions.md` bans comments and docstrings in code, tests, shell, YAML and Dockerfiles, with the exemptions and the planned lint rule in `docs/no-comments-rule.md`. Until that rule is built, the line sits under Judgment.

`conventions.md` also includes the session-size rules (one topic per chat, progress on the ticket with one message to the coordinator when done or blocked, and a fresh session with a short brief over a very long one). They come from a 14-day audit of Mac sessions in which cache reads were 66% of cost and four long chats were 55%.

Each kept rule says why it applies, and the instructions avoid emphasis words such as IMPORTANT or ALWAYS; [docs/unhobbling-harness-research.md](docs/unhobbling-harness-research.md) explains why.

Per-project CLAUDE.md files should only contain project-specific overrides.

---

## CLI Tools (`tools.md`)

Documented in `tools.md` (source of truth). Symlinked to `~/.claude/tools.md` and imported globally.

**Install:**
```bash
brew install ast-grep difftastic shellcheck sd scc yq hyperfine watchexec git-delta fd
```

| Tool | Replaces / Purpose |
|---|---|
| `ast-grep` (`sg`) | Structural code search/replace by AST pattern |
| `sd` | `sed` — PCRE regex, no escaping |
| `fd` | `find` — gitignore-aware, saner syntax |
| `yq` | `jq` for YAML/TOML/XML |
| `shellcheck` | Static analysis for generated shell scripts |
| `scc` | Codebase overview (LOC, language breakdown) |
| `difftastic` | Structural diff by AST (human-facing) |
| `delta` | Syntax-highlighted git diff pager (human-facing) |
| `hyperfine` | Statistical benchmarking |
| `watchexec` | File watcher for dev loops |

Already installed: `jq`, `gh`. Skipped: `comby` (deprecated).

---

## Memory

Facts Claude carries between sessions live in `~/.claude/projects/*/memory/` (one file per fact, indexed by `MEMORY.md`), project knowledge in Workbench memory documents, and project context in `~/code/wiki/`. This README does not copy them, so they cannot drift here.

---

## File Reference

| Path | Purpose |
|---|---|
| `~/.claude/settings.json` | Global hooks, plugins, status line, permissions |
| `~/.claude/settings.local.json` | Local overrides (e.g. `Bash(chmod:*)`) |
| `~/.claude/statusline.sh` | Status line shell script |
| `~/.claude/bash-history.log` | Audit log of all Bash commands |
| `~/.claude/skills/*/` | Personal skills (listed in the generated table above) |
| `~/.claude/projects/*/memory/` | Per-project persistent memories |
| `~/.claude/CLAUDE.md` | Global instructions loaded in every session; imports `tools.md` + `conventions.md` |
| `~/.claude/tools.md` | Symlink → `kegclaude/tools.md` |
| `~/.claude/conventions.md` | Symlink → `kegclaude/conventions.md` |
| `kegclaude/tools.md` | Source of truth for installed CLI tools and usage notes |
| `kegclaude/conventions.md` | Source of truth for coding and testing conventions |
| `~/code/wiki/workspace-router.md` | `~/code` routing guide (wiki repo); `~/code/CLAUDE.md` and `AGENTS.md` link to it |
| `kegclaude/hooks/lint-on-write-rs/` | Source of the installed `lint-on-write` hook |
| `kegclaude/slopkit/` | Shared lint kit vendored into every repo as `tools/slopkit/`; see [slopkit/README.md](slopkit/README.md) |
| `kegclaude/scripts/render_env_reference.py` | Regenerates the environment block in this README (`--check` in CI) |
| `kegclaude/startup-context-audit.md` | What each new chat loads at startup, and what to trim |
| `kegclaude/docs/code-review-rules-base.md` | Base `## Code Review Rules` section that every repo's `AGENTS.md` starts from; repos add their own rules below it |
| `kegclaude/docs/test-value-rules.md` | When a test is worth adding or keeping: distinct failure, existing-coverage check, red/green, protected coverage, no quotas, ceilings, triggers |
| `kegclaude/docs/review-finding-format.md` | Review finding format: each finding carries a reproduce command, or is labelled unverified and does not block; with a sample review |
| `kegclaude/docs/unhobbling-harness-research.md` | Audit of this setup against the "Unhobbling agent harnesses" post: which limits to keep, which to drop |
