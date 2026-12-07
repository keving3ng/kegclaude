# Startup Context Audit (AGENTCONFIG-5)

Status: **waiting for Kevin's decision.** Nothing in `~/.claude/` has been changed for this audit yet.

## Goal

Cut what every new chat loads before the first message. Turn off plugins, skills and connectors that are not used, and enable the rest only in the projects that need them.

## Baseline (audit of 2026-12-06)

| Measure | Tokens |
|---|---|
| Median first call, main session | about 88k |
| Median first call, subagent | about 59k |
| Main coordinator chat after each compaction | about 118k |

Approximate parts of the coordinator chat after compaction:

| Part | Tokens |
|---|---|
| System prompt and tool definitions | 52k |
| Invoked skills re-added after compaction | 17k |
| Skill list | 9k |
| MCP server instructions | 6k |
| Instruction files | 4k |

## Inventory and usage

This inventory comes from [README.md](README.md). The ticket also names Discord, design and engineering plugins, and connectors that need sign-in. README does not list design or engineering plugins or any sign-in connectors, so it may be out of date. The live list has to be read on the Mac.

The 30-day use counts and per-item startup sizes are **not measured yet**. The Mac's session transcripts and `~/.claude/settings.json` cannot be reached from this repository. Every "unknown" cell below needs a measurement on the Mac.

### Plugins

| Plugin | Purpose | Uses in last 30 days | Startup size |
|---|---|---|---|
| `discord` | Reply in Discord channels from Claude | unknown | unknown |
| `code-review` | PR code review agent | unknown | unknown |
| `github` | GitHub issue/PR tools | unknown | unknown |
| `typescript-lsp` | TypeScript language server tools | unknown | unknown |
| `code-simplifier` | Simplify and clean up changed code | unknown | unknown |
| `feature-dev` | Feature development with architecture focus | unknown | unknown |
| `claude-md-management` | Audit and improve CLAUDE.md files | unknown | unknown |
| `skill-creator` | Create and iterate on custom skills | unknown | unknown |
| `security-guidance` | Security review guidance | unknown | unknown |
| `claude-code-setup` | Automation recommendations | unknown | unknown |

### Custom skills (`~/.claude/skills/`)

| Skill | Needed in | Uses in last 30 days | Startup size |
|---|---|---|---|
| `deploy-to-jonas` | Repos that deploy to Jonas | unknown | unknown |
| `request-partiful-api-change` | `vball-tracker` only | unknown | unknown |
| `standup` | Any repo (`/standup`) | unknown | unknown |

### MCP servers

| Server | Purpose | Uses in last 30 days | Startup size |
|---|---|---|---|
| `sequential-thinking` | Scratchpad for multi-step reasoning | unknown | unknown |
| `playwright` | Browser automation | unknown | unknown |

### Not in README

Design and engineering plugins, and connectors that need sign-in, are named in the ticket but not documented here. Their names, use and size are open questions.

## Overlap

- **Code review:** `code-review`, `code-simplifier` and `security-guidance` overlap with each other. They may also overlap with review and simplify skills that Claude Code provides itself; check this on the Mac.
- **Discord:** only useful in sessions that talk to Discord.
- **Project-specific skills:** `request-partiful-api-change` applies only to `vball-tracker`. `deploy-to-jonas` applies only to repos that deploy to Jonas.
- **Rarely needed tools:** `skill-creator`, `claude-md-management` and `claude-code-setup` are for maintaining the Claude setup itself.

## Proposal (one yes/no decision)

This is a proposal, not a measured result. Confirm the 30-day use counts first, and keep anything that turns out to be used often.

**Turn off globally, enable only in projects that need them:**

- `discord` — only in the project that runs the Discord bot
- `typescript-lsp` — only in TypeScript repos
- `request-partiful-api-change` — only in `vball-tracker`
- `deploy-to-jonas` — only in repos that deploy to Jonas
- `playwright` — only in projects with a web UI to test

**Turn off globally:**

- `code-simplifier` and `security-guidance`, if `code-review` (or a built-in review skill) covers the same need
- `skill-creator`, `claude-md-management`, `claude-code-setup` — turn on for a session when working on the Claude setup
- `sequential-thinking`, if it was not used in the last 30 days
- Any design or engineering plugin, and any sign-in connector, with no use in the last 30 days

**Keep globally:** `github`, `code-review`, `standup`.

## Steps after Kevin decides

1. Record the decision (yes, no, or yes with exceptions) in this file.
2. On the Mac, measure the first-call size in a fresh session before any change.
3. Apply only the approved items in `~/.claude/settings.json` and the project settings that need them.
4. Measure the first-call size again in a fresh session, with the same model and directory.
5. Update the plugin, skill and MCP sections in README.md, and put the before and after numbers here.

## Open questions

- What are the 30-day use counts and startup sizes of each item? This needs the Mac's transcripts.
- Which design and engineering plugins and which sign-in connectors are enabled? They are not in README.
- Do any of these plugins overlap with skills built into Claude Code?
