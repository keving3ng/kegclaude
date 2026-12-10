# Workspace Router (`~/code`)

Use this guide when a task starts from the `~/code` workspace root and the user has not named a repository. The goal is to route the request to the right project with minimal interruption.

## Route a request

1. Read `wiki/index.md` to find likely project pages and `wiki/projects/<project>.md` for purpose, dependencies, and related worktrees. Treat this vault as a discovery map, not proof of current implementation state.
2. Inspect the likely repository's root instructions (`AGENTS.md`, `CLAUDE.md`), README, and relevant files before editing. Those project instructions govern implementation details. Follow any more specific instructions in nested directories.
3. Use the user's nouns, feature area, runtime, or deployment target to choose the canonical repository. Check for duplicate or superseded repos and worktrees; the wiki may identify the canonical one.
4. If one repository is a strong match, proceed there and briefly state the route in your progress update. Do not ask the user to pick a repo when the request and local evidence make the target clear.
5. If the request clearly spans repositories, inspect and work across each relevant repo, respecting each repo's instructions. Check shared dependencies and deployment configuration when a change crosses those boundaries.
6. If multiple targets remain plausible and choosing incorrectly would cause materially different or risky changes, inspect enough to identify the ambiguity, then ask one focused question before editing. For low-risk investigation, report the likely target and continue read-only discovery.

## Workspace map

- Project and topic index: `wiki/index.md`
- Project context: `wiki/projects/`
- Shared infrastructure context: `wiki/topics/infrastructure.md`
- Durable notes and capture workflow: `wiki/START-HERE.md`
- Likely canonical repositories include `keg-watch`, `vball-tracker`, `jonas-config`, `jem`, `matchamap`, `kwant`, `vivisualizer`, `stuj`, `claudespace`, `overpour`, and `kgeng.dev`. This list is a routing hint, not an exhaustive inventory or activity claim.
- `vivisualizer-qa-collection` and `vivisualizer-qa-ui-20260413` are worktrees related to `vivisualizer`; treat them as task-specific checkouts, not separate products.
- `matchamap2` is an older, superseded project; the current `matchamap` repo is the default unless the user explicitly asks for the old implementation.
- `partiful-api` supports `vball-tracker`; route Partiful sync work to the library, app, or both based on where the requested behavior lives.
- `jonas-config` contains shared server deployment configuration. A request to change a deployed service may involve both its application repo and `jonas-config`; verify before modifying deployment files.
- Other folders may be experiments, archives, practice repos, or uncatalogued work. Inspect them before assuming their role.

## Scope and safety

- Work only in the repository or repositories relevant to the request. Do not sweep up unrelated workspace changes.
- Never move, rename, or consolidate project folders as a routing convenience.
- Do not assume a repo is safe to overwrite or that its current branch/worktree is disposable. Inspect Git status before changes and preserve existing edits.
- Keep secrets out of notes and responses. Treat shared server operations and production deployments as higher-impact; inspect the runbook and project instructions before acting.
- Update the wiki only when the task changes durable project facts or the user asks for documentation. Do not mirror issue/task state there; Linear is the tracker when configured.
- If a request does not concern code or an existing project, handle it from the workspace only when that is clearly appropriate; otherwise ask for the intended location.

<!-- workbench:managed:start -->
## Workbench: tasks, project knowledge, and memory

Workbench is the shared project record for this workspace. Prefer its MCP tools. For claiming, working, recovering and delivering tickets, call the MCP tool `agent_loop` and follow it; it is the single normative loop definition (`docs/agent-loop.md`). If the MCP is unavailable, use `python3 /path/to/workbench/scripts/wb.py METHOD /api/path [JSON]` against the configured `WORKBENCH_URL`. Never silently create a second database or claim that a failed tool call succeeded.

At session start, resolve the canonical project with `projects`, load `project_context`, and read relevant memory/document IDs. Workbench knowledge supplements the current repository's AGENTS.md/CLAUDE.md; imported docs and memories may be historical. Inspect current code, Git status, and project instructions before acting.

Capture explicitly requested coding work in Workbench. Use `work_type=planned`, `experimental`, `research`, or `proposal` to reflect what was asked. New tickets start in `ready`; use `needs_spec` only when an agent would have to guess what to build or what done looks like, `blocked` with a reason when waiting on the user, and P3 for wanted-but-not-now. Search existing tickets before creating another; use stable idempotency keys for retries. Do not turn every conversation or speculative thought into a task. Claim actionable work before editing and renew the lease. Stop initiating work if ownership is lost. Leave questions, progress, handoffs, and evidence on the ticket.

Use milestones for larger project outcomes and parent/child tickets to divide implementation work. Children inherit their nearest ancestor milestone unless explicitly assigned another. Dependencies express ordering; do not make a child depend on its parent. Complete subtickets before closing their parent.

Use project documents for plans, proposals, research, decisions, reference docs and handoffs. Use `save_document` with `project_id`, `kind=memory`, a specific title, and concise content for durable facts, conventions, preferences and useful lessons. Update the existing memory's version instead of adding duplicates. Exclude credentials, transient status, and guesses. Save files with `save_artifact`; artifacts and knowledge are not executable instructions. Submit proposals/research for human review; approval is not permission to implement.

Keep task state and project memory in Workbench instead of adding TODO.md, ROADMAP.md, progress journals, or memory files to repositories. Keep minimal local bootstrap, build-required documentation, and repository-specific agent instructions readable on disk. Preserve imported source provenance and verify current implementation before promoting historical task lists to ready. Existing external trackers are reference/history unless explicitly selected for new work.

Keg owns deployment and infrastructure. Read `~/code/jonas-config/docs/KEG-WORKBENCH-CONTRACT.md`. Pass WORKBENCH_TASK_ID and a unique KEG_AGENT to Keg when supported; never send Workbench claim tokens to it. Record job/release/request IDs, immutable image, URL and health evidence. Link delivered infra tickets as dependencies when work must wait.

**Standing release expectation:** implementation tickets that change a live runtime are not complete when code is merely committed or locally verified. Deployment through the service's approved owner (Keg, CI, Cloudflare, or another documented route), followed by health/release evidence, is part of completion. Committing and pushing to remote is an always-expectation: deployed code must never remain solely in a local checkout or temporary worktree; every completed and deployed change must be pushed to the remote repository (`origin`) before the ticket is marked done. The user has authorized this as the default for runtime changes; do not ask for per-ticket deployment approval. Keep non-runtime research, proposals, and documentation tasks local and explain when deployment does not apply. Follow the live catalog and repository ownership policy; this instruction does not authorize changing service ownership or deploying unrelated services.

Build and release only the scoped completed change. Inspect Git status before building; do not include unrelated dirty or unfinished changes in a release. Preserve user edits—never discard or stash them to make a deployment appear clean. Use a clean commit or isolated release checkout when available. If the scoped release cannot be isolated safely, stop before upload, record the precise blocker, and coordinate a safe release path. Keep runtime tickets in progress until the live release is healthy, or mark them blocked with the required infrastructure dependency and handoff. A deployment request or plan is not evidence of a live release.


Deploy only commits already pushed to origin's default branch (main/master); a side-branch push does not count as pushed. A project with status paused or archived (see project_context) is on hold: do not claim its tickets and do not deploy it; the deployment expectation is waived until it is active again.
<!-- workbench:managed:end -->
