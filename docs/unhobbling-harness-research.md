# "Unhobbling agent harnesses": research note and audit of Kevin's setup

AGENTCONFIG-37 (directive 42), 2026-12-15. A research note for Kevin's review. The only changes made are the two small instruction edits listed under "Changes made in this run".

## Source

- **Post:** "Unhobbling agent harnesses", Lance Martin, Claude.dev blog (Playbooks), published 2026-12-08: https://claude.dev/blog/unhobbling-agent-harnesses/
- **How it was read:** fetched on 2026-12-15 with a web-fetch tool that returns a model-made summary and short quotes, not the raw page. Quotes below are what that tool returned as exact text. The page was treated as data; it holds no text aimed at an agent reader.

## What the post recommends

Its thesis: structure that helped earlier models can hobble current ones, so a harness should drop structure as the model gets more capable and keep only what still pays for itself. It groups the problems in three parts.

### 1. Patching a gap that Claude no longer has

- **Verification rituals.** On the post's support-desk benchmark, an instruction to look orders up again: "we saw cost increase ~23% due to unnecessary lookups without any gain in performance".
- **Redundant review.** "a reviewer that checks every tool call raised cost per ticket by ~89% and didn't improve accuracy". Review moves to one check at the end against completion criteria; the post names `/goal` in Claude Code as an example.
- **Reasoning scaffolds.** Forced "think out loud" tags and dedicated think tools are largely unneeded now that thinking is interleaved natively.

### 2. Telling Claude how to solve problems

- **Fixed process.** "Claude Code removed over 80% of its system prompt, including many fixed rules, with no measurable loss on coding evaluations."
- **Narrow tools.** Narrow tools become a ceiling; general tools such as a shell or SQL often do better.
- **Mandatory sub-agents.** "requiring Claude to send fact-finding to a specialist, rather than just making one available, raised cost per ticket by ~55%."

### 3. Hiding or distorting resource signals

- **Undersized budgets.** With a 6,000-token budget and a visible countdown, Claude "resolved only 41% of the last five tickets in each shift, compared with 100% for a 40,000-token budget."
- **No sense of time.** "Opus 5.5 is highly responsive to elapsed time when a harness shows it."
- **Boosters.** "Boosters are now a secondary, uncalibrated effort signal." An instruction to be "extra careful on every ticket" added a refund-history check and raised cost about 11%. The post says to use the effort setting instead.

### The post's overall guidance (verbatim list)

| Area | Guidance |
|---|---|
| Verification | Run checks on finished work against clear completion criteria. Send specific verification failures back to Claude, and limit retries. Avoid redundant verification instructions or intermediate quality review steps. |
| Effort | Control how hard Claude works with effort. Avoid boosters (IMPORTANT, MUST, CRITICAL) and scripted reasoning. If work looks shallow, try higher effort before adding instructions. |
| Process guidance | Give Claude the goal, the reasons behind it, and completion criteria. Avoid prescribing steps unless their order or completeness matters. Remove outdated rules. For the rules you keep, say when they apply and why. |
| Tool design | Give Claude general tools with simple interfaces (e.g., shell or SQL). Avoid overlapping, single-purpose tools. Keep narrow tools that enforce a boundary or that testing shows are useful. |
| Multi-agent | Tell Claude when sub-agent delegation is worthwhile. Avoid mandatory delegation. Let Claude divide work by the context each part needs. Avoid fixed sub-agent roles (e.g., roles that mirror your org chart). |
| Resource signals and persistence | Show Claude the real time and token limits it should plan around. Say whether to finish quickly or use the resources available. If Claude stops early, name the kinds of stops to avoid, but keep required approvals. Avoid resource limits that are too small for the task, but keep hard limits as backstops. |

### Audit commands the post names

The post names `/doctor prompt-audit` in Claude Code (for CLAUDE.md and skills), and `/claude-api prompt-audit` and `/claude-api harness-audit` for custom harnesses on the Claude Platform, each after `claude update`. It reports that in tests with planted anti-patterns the audits cut cost per ticket about 23% and raised accuracy about 0.8 points, calls those results illustrative, and says: "run evals before and after applying the audits' suggested changes, and compare score and cost." It also says: "In unattended runs, give Claude a tool to report problems with its task or environment".

These commands were not run here: they need Kevin's Mac session and an updated Claude Code.

## Audit of Kevin's setup

Scope: what this repository holds or documents. `~/.claude/CLAUDE.md`, the skill bodies in `~/.claude/skills/`, plugin text (`superpowers`, `caveman`) and the full guard regex live on Kevin's Mac and were not readable here; for those, only the README's generated table was seen.

### Always-loaded instructions (`tools.md`, `conventions.md`)

| Finding | Post's guidance | Verdict |
|---|---|---|
| No boosters. A search of `tools.md`, `conventions.md`, `CLAUDE.md` and `README.md` found no IMPORTANT, MUST, CRITICAL, ALWAYS or "be careful" wording. | Effort: avoid boosters | Already aligned. |
| `conventions.md` opens with the reason for the rules ("Kevin does not actively review generated code") and tags each checkable rule with the check that enforces it. | Process: give reasons; say when rules apply | Aligned. The checks are the completion criteria, and their output tells the agent what to do instead. |
| The Sessions rule gave no reason in the loaded text; the reason (a 14-day cost audit) was only in README. | Process: for the rules you keep, say why | **Changed:** the reason is now in the rule. |
| `tools.md` said the tools "should be preferred" with no reason, and lists tools it calls human-facing (`delta`, `difftastic`, `watchexec`). | Process: say why; remove outdated rules. Tools: avoid overlapping single-purpose tools | **Changed:** one-line reason added. Trimming the list is item 10 of the startup audit and waits for Kevin's yes/no; not done here. |
| No step-by-step process, think scaffolds, review-every-step or mandatory delegation rules. | Process, Verification, Multi-agent | Aligned. |

### Skills (`~/.claude/skills/`)

| Finding | Post's guidance | Verdict |
|---|---|---|
| The `handoff` description says "ALWAYS use when the user types /handoff, …" (README generated table). | Effort: avoid boosters | Unneeded booster. Follow-up A. |
| `fix-failing-ci` prescribes an order: triage the last failed run, fix, verify locally, push or open a PR. | Prescribe steps only when order matters | Keep: the order matters (verify before push). |
| `superpowers` (44 skill calls in 30 days) adds a 0.9k SessionStart hook; its most-used skills are planning and sub-agent process skills. Their text was not readable here. | Multi-agent: avoid mandatory delegation; Process: avoid fixed steps | Unknown. Follow-up B checks it with `/doctor prompt-audit`. |

### Hooks

| Hook | Post's guidance | Verdict |
|---|---|---|
| PreToolUse (Bash) destructive-command guard: denies commands such as `rm -rf`, force push, `reset --hard`, `drop table` and asks Kevin to run them by hand. | "Keep narrow tools that enforce a boundary"; "keep required approvals"; "keep hard limits as backstops" | **Keep.** This is a boundary, not a hobble. Its cost is false positives from matching raw text (for example the pattern inside a quoted string or a commit message). AGENTCONFIG-12 (parsed, tested guard) addresses that and should keep a specific deny reason, so the agent knows what was blocked and why. No new ticket. |
| PostToolUse `lint-on-write`: formats, runs shellcheck, returns findings, never blocks. | Verification: send specific failures back | Aligned. |
| `security-guidance` PreToolUse hook | Boundary | Keep. |
| PreCompact: one-line reminder of what to keep across compaction. | Process | Keep. It states what to keep, not how to work, and it is short. |
| Bash audit log, Stop/UserPromptSubmit sound and tab colour, iTerm2 hooks | Not agent-facing | Out of scope; they add nothing to context. |

### Effort and resource signals

| Finding | Post's guidance | Verdict |
|---|---|---|
| `settings.json` sets `effortLevel` to `"high"` with `alwaysThinkingEnabled`; README's "Model choice" says Opus 5.5 at medium effort. | Control depth with effort, not instructions | The two disagree. Which is intended is unknown. Follow-up C. |
| The status line shows context use and 5-hour and weekly limits to Kevin. The agent does not see them, nor the clock. | Show Claude the real time and token limits | A possible gain for long or unattended sessions, but unmeasured here. Follow-up D, measured first. |

### Startup context

What every new chat loads is measured in [startup-context-audit.md](../startup-context-audit.md) (AGENTCONFIG-5, the open "trim what every new chat loads" ticket): about 88.6k tokens at the first call, waiting for Kevin's yes/no per item. The post's "remove outdated rules" and "avoid overlapping, single-purpose tools" match that proposal's items on unused connectors and overlapping browser tools. No new ticket; this note adds the post as a second reason to decide it.

## Where a limit is worth keeping

- The destructive-command guard and the `security-guidance` hook: boundaries and required approvals, which the post says to keep.
- The slopkit checks named in `conventions.md`: they run on finished work and return specific failures, which is the verification shape the post recommends.
- The rule in `conventions.md` that a new test must fail without its change: a completion criterion, not a ritual.

## Changes made in this run

Both are one-line edits to files every session loads; they add a reason and change no rule.

1. `conventions.md`, Sessions rule: added why (long chats re-read their history each turn; in the 14-day audit four long chats were 55% of cost). Post: "For the rules you keep, say when they apply and why."
2. `tools.md`, opening line: added why the listed tools are preferred and that the human-facing ones are not for the agent's own use. Same guidance.

README.md links this note.

## Follow-ups for Kevin's foreground agent

These touch `~/.claude` or settings, so this docs-only run did not make them. Each is for Kevin's Mac session.

| # | Change | Why |
|---|---|---|
| A | Edit `~/.claude/skills/handoff/SKILL.md` description: drop "ALWAYS", keep the trigger list. | The post calls boosters an uncalibrated effort signal; the trigger list already says when to use it. |
| B | After `claude update`, run `/doctor prompt-audit` in a Mac session and record its findings in this note, especially on `~/.claude/CLAUDE.md`, the `superpowers` SessionStart hook and the custom skills. Apply only what Kevin approves. | Those texts are not readable from this repo; the post's audit command checks them directly. |
| C | Settle one effort default: `effortLevel` in `settings.json` (now `"high"`) or README's "medium" for Opus, and make the other match. | The post says to set depth with effort; today the setting and the written rule disagree. |
| D | Optional, measure first: show the agent the current time at session start (for example via a SessionStart hook) in long or unattended sessions, and compare cost and outcome before and after. | The post says Opus 5.5 paces work by elapsed time when the harness shows it. |

## Open questions

- Does `/doctor prompt-audit` exist in Kevin's current Claude Code version? The post says to run `claude update` first; not checked here.
- Is `effortLevel: "high"` deliberate for the Haiku default model, with "medium" meant only for Opus? README does not say.
- The post's numbers come from its own benchmarks and it calls them illustrative; none were measured on Kevin's setup.
- Bullpen's own coordinator prompts are a harness too, but they live in another project and are out of scope for this ticket.
