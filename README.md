# kegclaude

Kevin's Claude Code harness — personal AI workspace config, scripts, and documentation.

All the live config lives in `~/.claude/`. This repo documents what's set up, why, and how to recreate it.

---

## `~/code` Workspace Router

`workspace-router.md` is the shared routing guide for agents started from the `~/code` workspace root. The root-level `AGENTS.md` and `CLAUDE.md` are symlinks to this tracked source, so Codex and Claude Code use the same project map and routing rules.

Recreate the links after cloning this repo:

```bash
cd ~/code
ln -s kegclaude/workspace-router.md AGENTS.md
ln -s kegclaude/workspace-router.md CLAUDE.md
```

The router points agents to `wiki/` for project context, then to each repository's own instructions for implementation details.

---

## Status Line

Custom status line shown at bottom-left of the Claude Code input box.

**Script:** `~/.claude/statusline.sh`
**Config:** `~/.claude/settings.json` → `statusLine.command`

### Output format

```
sonnet-4-6 | main | [███░░░] 50% | 12.3k/1.2k/45.6k/8.9k | $0.05 | 5h:13% | wk:20%
```

| Segment | Source | Notes |
|---|---|---|
| Model name | `model.id` | Strips `claude-` prefix |
| Git branch | `workspace.current_dir` + `git symbolic-ref` | Hidden when not a git repo |
| Agent/style | `agent.name` or `output_style.name` | Hidden when value is "default" |
| Context bar | `context_window.used_percentage` | 6-block `█░` bar + percentage |
| Tokens | `total_input_tokens` / `total_output_tokens` / `total_cache_read_tokens` / `total_cache_write_tokens` | Format: `in/out/cache-read/cache-write` |
| Cost estimate | `total_input_tokens` + `total_output_tokens` | Rough estimate at Sonnet pricing ($3/$15/M) |
| 5h rate limit | `rate_limits.five_hour.used_percentage` | Claude.ai subscribers only |
| Weekly rate limit | `rate_limits.seven_day.used_percentage` | Claude.ai subscribers only |

### What's not available

The interactive permission mode (auto/plan/bypassPermissions) is not in the status line JSON — it's a UI-layer state that CC doesn't expose to the command. Closest proxy is `output_style.name`.

---

## Why the hooks and plugins are set up this way

The tables of hooks, plugins, skills and settings are generated (see "Environment reference" below), so they cannot drift. This section keeps only the reasons.

- **Stop and UserPromptSubmit hooks:** a sound and an orange terminal tab say Claude is done and waiting; submitting a prompt resets the tab colour, which means Claude is working.
- **PreToolUse (Bash) guard:** a regex over the raw command text denies destructive commands and asks Kevin to run them by hand. Replacing it with a parsed, tested guard is AGENTCONFIG-12 and needs Kevin's review. The second Bash hook is an async audit log at `~/.claude/bash-history.log`.
- **PostToolUse (Write|Edit):** formats JS/TS files with `biome` and never blocks on an error. `hooks/lint_on_write.py` does that and also runs `shellcheck -f gcc` on written shell scripts, returning findings to the agent. It is in this repo but not yet installed: Kevin switches the hook command in `~/.claude/settings.json` to `python3 ~/code/kegclaude/hooks/lint_on_write.py`.
- **PreCompact:** reminds Claude to keep task state, open questions, file paths in progress and key decisions.
- **Plugins:** a startup-size audit of plugins, skills and MCP servers, with a proposal to trim them, is in [startup-context-audit.md](startup-context-audit.md). It is waiting for Kevin's decision.

<!-- generated:env:start -->
## Environment reference (generated)

Generated from `~/.claude/settings.json` and `~/.claude/skills/*/SKILL.md` by
`python3 scripts/render_env_reference.py`. Do not edit between the markers; change the
environment, then regenerate. `--check` fails when this block is stale.

### Settings

| Setting | Value |
|---|---|
| `advisorModel` | `"opus"` |
| `agentPushNotifEnabled` | `true` |
| `alwaysThinkingEnabled` | `true` |
| `effortLevel` | `"high"` |
| `inputNeededNotifEnabled` | `true` |
| `model` | `"sonnet"` |
| `outputStyle` | `"Concise"` |
| `skipAutoPermissionPrompt` | `true` |
| `skipDangerousModePermissionPrompt` | `true` |
| `voiceEnabled` | `true` |

### Status line

Command: `bash ~/.claude/statusline.sh`

### Plugins

| Plugin | State |
|---|---|
| `caveman@caveman` | enabled |
| `claude-code-setup@claude-plugins-official` | disabled |
| `claude-md-management@claude-plugins-official` | disabled |
| `code-review@claude-plugins-official` | enabled |
| `code-simplifier@claude-plugins-official` | disabled |
| `discord@claude-plugins-official` | disabled |
| `feature-dev@claude-plugins-official` | enabled |
| `frontend-design@claude-plugins-official` | enabled |
| `github@claude-plugins-official` | enabled |
| `security-guidance@claude-plugins-official` | enabled |
| `skill-creator@claude-plugins-official` | disabled |
| `superpowers@claude-plugins-official` | enabled |
| `typescript-lsp@claude-plugins-official` | enabled |

### Hooks

| Event | Matcher | Command |
|---|---|---|
| Notification | any | `"/Users/kevingeng/.config/iterm2/it2" handle-agent-hook` |
| PermissionRequest | any | `"/Users/kevingeng/.config/iterm2/it2" handle-agent-hook` |
| PostToolUse | `Write\|Edit` | `file=$(jq -r '.tool_input.file_path // empty'); ext="${file##*.}"; if [[ "$ext" =~ ^(js\|ts\|jsx\|tsx\|mjs\|cjs)$ ]] && [ -f "$file" ]; then b...` |
| PostToolUse | any | `"/Users/kevingeng/.config/iterm2/it2" handle-agent-hook` |
| PreCompact | any | `echo '{"systemMessage": "Before compacting: preserve current task state, open questions, file paths in progress, and key decisions."}'` |
| PreToolUse | `Bash` | `cmd=$(jq -r '.tool_input.command // empty'); if echo "$cmd" \| grep -qiE '(rm -rf\|git push.*--force\|drop table\|reset --hard\|git clean -f\|g...` |
| PreToolUse | `Bash` | `jq -r '"[" + (now \| strftime("%H:%M:%S")) + "] " + (.tool_input.command // "")' >> ~/.claude/bash-history.log 2>/dev/null \|\| true` |
| PreToolUse | any | `"/Users/kevingeng/.config/iterm2/it2" handle-agent-hook` |
| SessionEnd | any | `"/Users/kevingeng/.config/iterm2/it2" handle-agent-hook` |
| SessionStart | any | `node "/Users/kevingeng/.claude/hooks/caveman-activate.js"` |
| SessionStart | any | `"/Users/kevingeng/.config/iterm2/it2" handle-agent-hook` |
| Stop | any | `afplay -v 0.5 /System/Library/Sounds/Purr.aiff` |
| Stop | any | `printf "\033]6;1;bg;red;brightness;255\a\033]6;1;bg;green;brightness;128\a\033]6;1;bg;blue;brightness;0\a" > /dev/tty` |
| Stop | any | `"/Users/kevingeng/.config/iterm2/it2" handle-agent-hook` |
| StopFailure | any | `"/Users/kevingeng/.config/iterm2/it2" handle-agent-hook` |
| SubagentStop | any | `"/Users/kevingeng/.config/iterm2/it2" handle-agent-hook` |
| UserPromptSubmit | any | `printf "\033]6;1;bg;*;default\a" > /dev/tty` |
| UserPromptSubmit | any | `node "/Users/kevingeng/.claude/hooks/caveman-mode-tracker.js"` |
| UserPromptSubmit | any | `"/Users/kevingeng/.config/iterm2/it2" handle-agent-hook` |

### MCP servers in settings.json

none configured in settings.json

### Skills (`~/.claude/skills/`)

| Skill | Description |
|---|---|
| `deploy-to-jonas` | Use when setting up a new repo or service to be deployed to Jonas (Kevin's homelab Unraid server), or when choosing how to deploy something new to Jonas. |
| `deslopify` | Strip the "AI-generated" look and voice out of a web page, component, or block of UI copy. Rewrites design (gradient-everything, centered hero + 3 feature cards, glassmorphism, emoji icons, fake stats) and copy ("unlo... |
| `fix-failing-ci` | Use when CI checks are failing on the current repo and you need to diagnose and fix them. Triages the most recent failed run, applies fixes, verifies locally, then pushes or opens a PR. |
| `handoff` | Generate a copy-paste handoff document to resume work in a new session after clearing context. ALWAYS use when the user types /handoff, mentions clearing context, wants a summary to paste into a fresh conversation, or... |
| `request-partiful-api-change` | Use when working in vball-tracker (or any partiful-api consumer) and a needed change belongs in the keving3ng/partiful-api package — new endpoints, auth changes, type fixes, etc. Do NOT use for vball-tracker-specific... |
| `standup` | Summarize recent work across git repos. Use when the user asks what they've been working on, wants a standup summary, or needs to recap recent progress. |
| `todo` | Capture an idea, task, or note to address later by appending it to ~/.claude/todo.md. Use when the user says "todo", "/todo", "note this for later", "add to my list", "remind me to", "I should do this later", "jot thi... |
| `wiki-github-scan` | Scan GitHub repos and local ~/code/ for recent activity since the last scan, then update the wiki at ~/code/wiki/ accordingly — creating new project pages, updating changed ones, and refreshing the index. Use when the... |
| `wiki-maintain` | Run a full maintenance pass on ~/code/wiki/ — GitHub scan, topic refresh, lint, and status updates — all in one go. Use when the user says "maintain the wiki", "update the wiki", "run wiki maintenance", "/wiki-maintai... |
| `wiki-refresh-topics` | Re-read source files from actual project repositories to update cross-cutting topic pages in ~/code/wiki/topics/ — keeping pages like "infrastructure", "discord-webhooks", "deployment" current as projects evolve. Also... |
| `wiki-web-ingest` | Deeply read web content (API docs, specs, guides, reference pages) and synthesize it into a well-structured wiki page at ~/code/wiki/ with source links preserved for future re-fetching. Use when the user says "add thi... |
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

`conventions.md` also includes the session-size rules (one topic per chat, progress on the ticket with one message to the coordinator when done or blocked, and a fresh session with a short brief over a very long one). They come from a 14-day audit of Mac sessions in which cache reads were 66% of cost and four long chats were 55%.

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

## Pending settings changes

### Auto-compaction at 200k (not yet applied)

Planned: compact sessions near 200k tokens instead of the default window. The current Claude Code docs (checked 2026-12-07) list these ways to set it:

- `"autoCompactWindow": 200000` in `~/.claude/settings.json` applies to every model. A per-model window saved with `/autocompact` (stored under `modelSettings`) takes precedence over it for that model.
- `CLAUDE_CODE_AUTO_COMPACT_WINDOW=200000` in the environment takes precedence over the setting, the `/autocompact` command and the `--autocompact` flag.
- `/autocompact` with no value shows the current session's window.

The docs say the desktop app reads the same settings files as the terminal. They also say a local Desktop session runs its own Claude Code version, shown in the Code tab, and Desktop scheduled tasks use a 1M window when no window is set. Whether a Desktop session honours a 200k window has not been checked yet.

Open: add `autoCompactWindow` to `~/.claude/settings.json` on the Mac, run `/autocompact` in a terminal and a Desktop session to confirm 200k, and watch one long session compact near 200k. Then remove this section; the setting will show in the generated settings table.

---

## Project Memories

Key facts Claude carries across sessions (stored in `~/.claude/projects/*/memory/`):

### Kevin's profile

- Runs private volleyball sessions in Ottawa, manages via Partiful
- Comfortable with TypeScript/Node/Docker, opinionated on architecture
- Self-hosted everything: Zot (Docker), Verdaccio (npm), Jonas (Unraid homelab)
- Mobile-first UI matters (checks guest lists on-site)
- Commits directly to `main`, no PRs on personal projects

### Jonas homelab infrastructure

- **Server:** Jonas, Unraid, amd64, Docker
- **Local IP:** LAN IP / jonas.local (stored in jonas-config/.env)
- **Remote access:** Tailscale
- **Zot registry:** `${TAILSCALE_IP}:5000` (plain HTTP)
- **Verdaccio npm:** `${TAILSCALE_IP}:4873` (`@keg/*` scope)
- **SSH:** root, credentials in `jonas-config/.env`
- **CI secrets:** `TAILSCALE_AUTH_KEY`, `TAILSCALE_IP`, `ZOT_PASSWORD`, `JONAS_SSH_PRIVATE_KEY`
- **Data persistence:** `/mnt/user/appdata/<service>/`

### vball-tracker

- Next.js 14 App Router, TypeScript, Tailwind + shadcn/ui, SQLite (better-sqlite3), Docker
- `@keg/partiful-api` from Verdaccio — Partiful + Firestore client
- All `fetch` in server-side code needs `cache: 'no-store'` (Next.js 14 caches POSTs → stale Firebase tokens → 401s)
- Port `3000`, data at `/mnt/user/appdata/vball-tracker`
- Full CI/CD pipeline live as of 2026-03-28

---

## File Reference

| Path | Purpose |
|---|---|
| `~/.claude/settings.json` | Global hooks, plugins, status line, permissions |
| `~/.claude/settings.local.json` | Local overrides (e.g. `Bash(chmod:*)`) |
| `~/.claude/statusline.sh` | Status line shell script |
| `~/.claude/bash-history.log` | Audit log of all Bash commands |
| `~/.claude/skills/deploy-to-jonas/` | Deploy to Jonas skill |
| `~/.claude/skills/request-partiful-api-change/` | Partiful API change request skill |
| `~/.claude/skills/standup/` | Standup summary skill |
| `~/.claude/projects/*/memory/` | Per-project persistent memories |
| `~/.claude/CLAUDE.md` | Global instructions loaded in every session; imports `tools.md` + `conventions.md` |
| `~/.claude/tools.md` | Symlink → `kegclaude/tools.md` |
| `~/.claude/conventions.md` | Symlink → `kegclaude/conventions.md` |
| `kegclaude/tools.md` | Source of truth for installed CLI tools and usage notes |
| `kegclaude/conventions.md` | Source of truth for coding and testing conventions |
