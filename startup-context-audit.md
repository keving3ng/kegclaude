# Startup Context Audit (AGENTCONFIG-5)

Status: **measured 2026-12-14, waiting for Kevin's yes/no per item.** Nothing in `~/.claude/` has been changed for this audit yet.

## Goal

Cut what every new chat loads before the first message. Turn off plugins, skills and connectors that are not used, and enable the rest only in the projects that need them.

## Baseline (audit of 2026-12-06)

| Measure | Tokens |
|---|---|
| Median first call, main session | about 88k |
| Median first call, subagent | about 59k |
| Main coordinator chat after each compaction | about 118k |

## How this was measured (Mac, 2026-12-14)

- **Startup tokens:** characters / 4, taken from the session transcripts in `~/.claude/projects/*/*.jsonl` (attachments `prompt_snapshot`, `skill_listing`, `mcp_instructions_delta`, `deferred_tools_delta`, `agent_listing_delta`, `instructions`, and SessionStart hook output). Each figure is the median over main sessions from the last 30 days (about 50 sessions with that data). Chars / 4 undercounts JSON tool schemas, so treat sizes as lower bounds.
- **First-call size:** `input + cache_read + cache_creation` tokens of the first assistant turn in 599 transcript files modified in the last 30 days.
- **30-day uses:** `tool_use` blocks in assistant messages (all tool names, grouped by MCP server) and `Skill` tool calls, across all 599 files including subagent files. A tool's name is listed ("deferred") until used, so a server with 0 uses still costs its tool names and instructions.
- **Slash commands:** `/handoff`, `/todo`, `/standup` and similar typed by Kevin are not recorded as `Skill` calls. Transcripts show only `/model`, `/compact`, `/usage`, `/auto-mode-setup` and `/opt` typed by Kevin, so "0" for a custom skill means no model-invoked use and no typed use found.

## Measured startup (median main session)

| Measure | Tokens |
|---|---|
| First call, main session (n=106, p25 85.7k, p75 89.8k) | **88.6k** |
| First call, subagent (n=491) | 59.3k |

| Part of the first call | Tokens |
|---|---|
| Tool schemas loaded at start (55 tools) | 43.2k |
| System prompt | 9.2k |
| Skill listing (all sources) | 7.5k |
| Instruction files (CLAUDE.md, imports, MEMORY.md) | 3.8k |
| MCP server instructions | 3.5k |
| Deferred tool names (no schemas) | 2.3k |
| Agent listing | 1.7k |
| SessionStart hooks (superpowers 0.9k, caveman 0.4k) | 1.3k |
| Output style | 0.4k |
| **Attributed total** | **72.9k** |
| Not attributed (message framing, JSON overhead, chars/4 undercount) | about 15.7k |

Tool schemas loaded at start, by source (median tokens): Claude Code built-in tools 17.8k, `hearthbot` 8.3k (only in the 5 of 50 sessions that run Hearthbot), `Claude_Browser` 7.9k, `claude-artifacts` 6.9k, `ccd_turn` 3.0k, iOS Simulator 2.8k, `ccd_session` 1.6k, `visualize` 1.3k, `claude-code-remote` 1.3k (17 sessions), Claude Docs 0.7k, `terminal` 0.5k.

Skill listing by source (tokens): Claude Code built-ins and `~/.claude/skills` 2.7k, `anthropic-skills` 1.2k, `desktop-commander` 1.1k, `engineering` 0.7k, `design` 0.5k, `superpowers` 0.4k, `cowork-plugin-management` 0.2k, everything else under 0.15k each.

## Inventory and usage

Enabled in `~/.claude/settings.json` (`enabledPlugins`): `caveman`, `code-review`, `feature-dev`, `frontend-design`, `github`, `security-guidance`, `superpowers`, `typescript-lsp`. Already off: `discord`, `code-simplifier`, `claude-md-management`, `claude-code-setup`, `skill-creator`. There are no `mcpServers` in settings.json, so `sequential-thinking` and `playwright` from the old README are not configured there. The `engineering`, `design`, `desktop-commander`, `anthropic-skills` and `cowork-plugin-management` skills, and the Notion, Strava, Intervals, Claude Docs, computer-use, Chrome and iOS Simulator connectors, come from the Claude app, not from `settings.json`. Ten servers inside the `engineering` and `design` plugins (figma, intercom, asana, atlassian, datadog, github, linear, notion, pagerduty, slack) need sign-in and are not signed in.

### Plugins in settings.json

| Plugin | Startup tokens | Uses, 30 days | Note |
|---|---|---|---|
| `superpowers` | 1.3k (listing 0.4k, SessionStart hook 0.9k) | 44 skill calls (brainstorming 14, writing-plans 14, subagent-driven-development 10, others 6) | used |
| `caveman` | 0.8k (hook 0.4k, output style 0.4k, listing 0.04k) | active every session | conventions rule |
| `feature-dev` | about 0.35k (listing 0.03k, 3 agents about 0.3k) | 0 | |
| `frontend-design` | 0.01k | 8 | used |
| `code-review` | 0.01k | 0 | overlaps built-in `/code-review` |
| `security-guidance` | 0 (PreToolUse hook only) | hook runs on tool calls | security hook |
| `typescript-lsp` | under 0.1k (deferred `LSP` name) | 0 | |
| `github` | 0 (its MCP does not load; no tools in any snapshot) | 0 | uses `gh` CLI instead |

### Custom skills (`~/.claude/skills/`)

| Skill | Startup tokens | Uses, 30 days |
|---|---|---|
| `deslopify` | 0.07k | 6 |
| `deploy-to-jonas` | 0.04k | 2 |
| `wiki-web-ingest`, `wiki-refresh-topics`, `wiki-github-scan`, `wiki-maintain` | 0.27k together | 0 |
| `request-partiful-api-change` | 0.06k | 0 |
| `handoff`, `todo`, `fix-failing-ci`, `standup` | 0.22k together | 0 |

### Connectors and MCP servers (instructions + schemas + names)

| Server | Startup tokens | Uses, 30 days |
|---|---|---|
| `hearthbot` | 8.3k, only in sessions that use it | 144 |
| `Claude_Browser` (preview/browser pane) | 7.9k | 1,258 |
| `claude-artifacts` | 7.7k | 414 |
| `ccd_turn`, `ccd_session`, `ccd_session_mgmt`, `ccd_host`, other `ccd_*` | about 5.2k | 2,500+ |
| `workbench` | 0.5k | 6,423 |
| iOS Simulator | 2.85k | 0 |
| computer-use | 1.8k | 0 |
| Notion connector | 1.5k | 2 |
| Intervals | 1.2k | 78 |
| `visualize` | 1.3k | 4 |
| `claude-code-remote` | 1.3k | 114 |
| Desktop Commander | 0.6k (names 0.4k, instructions 0.2k; plus listing 1.1k above) | 1 |
| Claude Docs | 0.5k | 64 |
| Chrome (`claude-in-chrome` + `Control_Chrome`) | 0.5k | 0 |
| Strava | 0.45k | 26 |
| `terminal` | 0.5k | 26 |

## Overlap

- **Code review:** the `code-review` plugin and Claude Code's built-in `/code-review` do the same job. Both are tiny at startup (about 10 tokens), so removing one saves nothing measurable.
- **Browser:** `Claude_Browser` is used 1,258 times. `claude-in-chrome`, `Control_Chrome` and computer-use have 0 uses.
- **App skills Kevin does not use:** `engineering` and `design` (17 skills), `desktop-commander` (6), `anthropic-skills` except `deep-research` (14).

## Proposal: one yes/no per item

Ordered by expected saving per new session. Saving is tokens removed from the first call; subagents (59k) shrink only for tool-schema items. Sum of all items: about 14k, which is 16% of the 88.6k median. Items 1 to 6 are connector or app-skill settings in the Claude app, not `settings.json`; 7 to 12 are plugin toggles or files in `~/.claude`.

| # | Item | Startup tokens | 30-day uses | Recommendation | Saving |
|---|---|---|---|---|---|
| 1 | iOS Simulator connector | 2.85k | 0 | disable; turn on in iOS projects | 2.85k |
| 2 | computer-use connector and its skill | 1.8k | 0 | disable | 1.8k |
| 3 | Desktop Commander plugin (6 skills, 25 tools) | 1.7k | 1 tool call, 0 skills | disable | 1.7k |
| 4 | Notion connector | 1.5k | 2 | disable; Workbench holds the project record | 1.5k |
| 5 | `engineering`, `design`, `cowork-plugin-management` app skills (19 skills, 10 sign-in servers) | 1.4k | 0 | disable | 1.4k |
| 6 | `visualize` (inline widgets) | 1.3k | 4 | disable, or defer-load | 1.3k |
| 7 | `anthropic-skills` except `deep-research` | 1.2k listing | 6 (deep-research only) | trim to `deep-research` | 0.9k |
| 8 | `~/code/CLAUDE.md` Workbench and release paragraphs | 2.0k | every session in `~/code` | trim; point to the `agent_loop` doc instead of restating it | 0.8k |
| 9 | Chrome connectors (`claude-in-chrome`, `Control_Chrome`) | 0.5k | 0 | disable | 0.5k |
| 10 | `~/.claude/tools.md` CLI tool list | 0.58k | n/a | trim to the tools Claude would not know to prefer | 0.35k |
| 11 | `feature-dev` plugin (1 skill, 3 agents) | 0.35k | 0 | disable | 0.35k |
| 12 | `wiki-*` skills (4) and `request-partiful-api-change` | 0.33k | 0 | defer-load: move to `~/code/wiki/.claude/skills` and `vball-tracker/.claude/skills` | 0.33k |

**Keep (not on the list):** `caveman` (conventions rule, active every session), `conventions.md`, `security-guidance` hooks and the PreToolUse destructive-command guard (security), `superpowers` (44 uses; its 0.9k SessionStart hook stays), `frontend-design` (8), `Claude_Browser` (1,258), `claude-artifacts` (414), `workbench` (6,423), all `ccd_*` (2,500+), `hearthbot` (144, loads only when used), `claude-code-remote` (114), Claude Docs (64), Intervals (78), Strava (26), `terminal` (26), `deslopify` (6), `deploy-to-jonas` (2). `code-review`, `github` and `typescript-lsp` cost under 0.1k each and stay as they are. `handoff`, `todo`, `fix-failing-ci` and `standup` cost 0.22k together; keep because Kevin types them as slash commands, which transcripts do not count.

**Not reducible from here:** built-in tools 17.8k, the system prompt 9.2k and built-in skills (about 2k) are part of Claude Code itself, and subagents inherit the same schemas.

## Steps after Kevin decides

1. Record the decision per item (yes, no, or yes with exceptions) in this file.
2. Apply only the approved items: plugin toggles in `~/.claude/settings.json`, connectors and app skills in the Claude app, file moves under `~/.claude/skills` and edits to `~/code/CLAUDE.md`. These edit `~/.claude`, so Kevin does it or explicitly asks a Mac session to.
3. Measure the first-call size again in a fresh session, with the same model and directory, using the method above (median `input + cache_read + cache_creation` of the first assistant turn). Put before and after here.
4. Update the plugin, skill and MCP sections in README.md. Its `sequential-thinking` and `playwright` entries do not match the current settings.

## Open questions

- Does Kevin use the iOS Simulator connector for any app in `~/code`? It had 0 uses in 30 days, but a new iOS project would need it.
- Are `/handoff`, `/todo` and `/standup` typed often? Transcripts do not record typed skill invocations, so their use is unknown.
- Which of items 1 to 6 can be toggled per project in the app, and which only globally? Check in the app before applying.
