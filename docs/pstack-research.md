# pstack research: what it is and how it fits our agent workflow

AGENTCONFIG-34, 2026-12-14. A research note for Kevin's review. Nothing was installed.

## Summary

pstack is a Cursor plugin pack by poteto (Lauren Tan). It contains 36 skills, 24 one-rule "principle" skills, 22 `poteto-mode` playbooks, 2 subagents, a 10-chapter guide and a Cursor-only automation pack ("benny"). It also ships a generated Claude Code copy.

**Recommendation: (c), port ideas into our own skills and conventions. Do not install the plugin.** If Kevin wants some of it verbatim, vendor at most four small, read-only skills (b) and pin them to the SHA below.

Installing the plugin as-is (a) brings these problems:

- **Its defaults break our model rules.** It runs Opus 5.5 at xhigh, puts Fable 5.2 on every review panel, and gives one panel seat to Gemini.
- **Its main mode skill contradicts Bullpen.** It acts without asking, opens PRs, force-pushes, merges stacks and deletes worktrees.
- **Setup writes into `~/.claude`.** `setup-pstack` writes a rule file there that every session then loads.
- **Its scripts install and download on first run.** One does an npm install, another downloads JDK, TLA+ and Lean toolchains. One skill pipes a remote install script into `sudo sh`.

## Source and pin

| Item | Value |
|---|---|
| Repository | `cursor/plugins`; folder named in the ticket: https://github.com/cursor/plugins/tree/main/pstack |
| Pinned commit read | `0a7e681e52d45436846fd182ca728e7d5b5f7435` (2026-12-13, "Merge pull request #1519") |
| Plugin version | `0.15.51` in all three manifests (`pstack/plugin.json`, `pstack/.cursor-plugin/plugin.json`, `harness/pstack/claude-code/.claude-plugin/plugin.json`) |
| Licence | MIT |
| Claude Code copy | `harness/pstack/claude-code/`, listed in the repo's `.claude-plugin/marketplace.json` as `pstack`. It installs as `pstack@cursor-plugins`. |
| Read | Every `SKILL.md`, `references/*.md`, playbook, agent, guide chapter, `README.md`, the Claude Code adapter doc and the benny pack. Scripts were read and never run. The statechart test corpus (TLA+/Lean fixtures) was skimmed only. |

## How the Claude Code adapter works

The Claude Code copy (`harness/pstack/claude-code/`) is generated from `pstack/`. It is **not a port**.

- **Light changes.** Most skills gain one line, "read the Claude Code adapter once per session". Playbooks, agents and scripts are byte-identical to the Cursor originals, so they still name Cursor tools and `~/.cursor` paths.
- **Translation happens at runtime.** The model reads `docs/harness/claude-code.md` each session and maps names as it goes:
  - Tools: `Task` becomes `Agent`. `readonly` becomes `Explore`. A cloud agent becomes a worktree.
  - Model slugs: `claude-opus-5-5-xhigh-fast` becomes `model: "opus"` with `effort: "xhigh"`. A Gemini slug drops `model` and silently runs on the session model.
  - Model rule file: `~/.cursor/rules/pstack-models.mdc` becomes `~/.claude/rules/pstack-models.md`.
  - Transcripts are read from `~/.claude/projects/<slug>/*.jsonl`.
- **Cursor-only steps are skipped.** Steps that need Automations, Bugbot or cloud agents are skipped with the line "Skipped in Claude Code: ...". The adapter says: "Do not stop, ask, or retry."
- **Skills are user-invoked only.** 59 of 60 skills set `disable-model-invocation: true`; `setup-pstack` is the exception. They run only when typed as `/pstack:<name>` or read by `poteto-mode`. To chain skills, the adapter tells the model to `Read` the other `SKILL.md`, because "the Skill tool refuses most pstack skills".
- **No hooks, no MCP servers, no auto-update.** The plugin ships none of these. Its README says Claude Code leaves auto-update off for third-party marketplaces. Turning it on is a manual step in `/plugin`.

## Conflicts with our setup

| Area | pstack | Ours | Effect |
|---|---|---|---|
| Model and effort | Code, prose and judgment run on Opus 5.5 at xhigh. Panels and verifiers run on Opus high. `poteto-agent` frontmatter says `model: claude-opus-5-5-xhigh-fast`. | README "Model choice": Opus 5.5 at medium, or Haiku. Never Sonnet. Fable only when Kevin names it. | Every pstack spawn passes `effort: xhigh` or `high`, above our cap. `setup-pstack`'s `small` budget lowers the defaults to Opus medium/low. |
| Fable | Fable 5.2 has a seat on every review and design panel (arena, interrogate, poteto-mode). Outside a panel it also runs after two failed Opus runs. | Fable only when named. | It runs without being named. The `fable high` lines would have to be removed by hand. |
| Non-Claude models | Panels include `gemini-4-neon-xhigh`. arena, no-prose, eval and show-me-your-work require a judge "from another vendor". | No non-Claude models in the harness. | The adapter turns the Gemini seat into the session model and says so. A cross-vendor judge cannot be found, so those checks are weaker than they claim. |
| API-credit routing | Not covered. | Not documented in this repo. | Open question (below). |
| Two "mode" skills | `poteto-mode` routes every task to a playbook and runs other skills. pstack's README says "i don't believe in planning". | superpowers (brainstorming, writing-plans, subagent-driven-development, TDD, verification) is enabled. The startup audit counted 44 uses. | Two competing routers. pstack's `tdd` skips the test when the path is "expensive or unclear". Our `conventions.md` requires a new test that fails without its change. |
| Autonomy | `poteto-mode`: "Just do it. Use any MCP tool." It proceeds on team chat and ticket updates. `worker.md`: "Never call a tool that shows a person a question", and every PR opens ready for review. | Bullpen runs push to `main` only, open no PRs and never update tickets themselves. Hard-to-reverse actions need confirmation. | The opening-a-pr, babysit, shipping and autopilot playbooks contradict the Bullpen lifecycle outright. |
| Writes outside the repo | `setup-pstack` overwrites `~/.claude/rules/pstack-models.md`, which loads into every session. `reflect` and `automate-me` write skill copies to `~/.claude/skills/`. `pause-safely` writes `/tmp/<slug>-resume.md`. arena writes `/tmp/arena-*`. | `~/.claude` is documented here and changed deliberately. | Unreviewed config would appear in `~/.claude`. |
| Session shape | Guide chapter 02 says to type "new task" to switch subjects in the same chat. | `conventions.md`: one topic per chat, and a fresh session over a long one. | Direct contradiction. |
| Comments and suppressions | `comment-sicko` may remove `eslint-disable` / `@ts-ignore` when it judges a rule "faulty, pedantic, or style-only". | slopkit ignores inline suppressions and reports them as findings. | Already covered better by slopkit. |
| Writing style | `technical-writing` bans semicolons, em dashes and slashes, and indents code snippets with tabs. | Not defined here. | Would fight existing docs if it ran. |

## Security notes

The plugin is third-party code. If installed, its skill text could run in any session where it is invoked.

| Where | What it does |
|---|---|
| `poteto-mode/scripts/watch-pr/watch-pr` + `bootstrap.ts` | On first run it does `bun install --frozen-lockfile` from the npm registry, then re-runs itself. Dependencies: `commander@14.0.0`, plus devDependencies `typescript` and `bun-types` declared as `latest` and pinned only by `bun.lock` (typescript 7.0.2 with 20 optional native packages). Writes stay inside the plugin's `scripts/` folder. After that it only reads: `gh pr view/list/checks` and `gh api graphql` queries. It runs no mutations. |
| `poteto-mode/scripts/worktree-audit.sh` | Runs `git fetch origin` and `gh pr list --author @me --limit 1000`. It runs `rg` over `$HOME/.cursor/projects/...`, a path the adapter never remapped. It deletes nothing itself. |
| `worktree-cleanup` playbook | Runs `git worktree remove --force`, `rm -rf` and `xcrun simctl delete all`, and suggests clearing caches. The playbook itself says it is the one that deletes user state with no code review. |
| `shipping`, `autopilot-*` playbooks | Run `gh pr merge --squash`, arm `--auto` merge, run `gh pr edit --base` and push `--force-with-lease`. |
| `statechart` scripts | The launcher runs TypeScript under node, bun or deno and spawns a detached worker and a "janitor" process. On first use it runs `mise install` for a Temurin JDK, `tla2tools@1.7.4` and Lean v4.34.1 from GitHub releases. The notes say the downloads are sha256-pinned; this was not checked. A user `--view` file is loaded with dynamic `import()`, so it runs as code. `references/render.md` says to npm-install `pele@1.9.0` outside the repo. |
| `make-bot-ui` | `curl -fsSL https://tailscale.com/install.sh \| sudo sh`, then `sudo tailscale up`. It serves a page bound to `0.0.0.0`. Most of the skill needs Cursor Automations. |
| `reframe`, `recall` | reframe opens every link it cites (web fetch). recall reads transcripts under `~/.claude/projects/` and queries every connected MCP source. |
| `show-me-your-work/scripts/log.sh` | Bash only: `mkdir -p` and append to a TSV. It neutralises spreadsheet formulas. Low risk. |

If any of it is ever installed or vendored:

- Pin it to `0a7e681e52d45436846fd182ca728e7d5b5f7435` and keep marketplace auto-update off.
- Do not run `setup-pstack`. Our model rules stay in README "Model choice", not in `~/.claude/rules/`.
- Leave out `poteto-mode/scripts/`, `statechart/scripts/`, `make-bot-ui` and the worktree-cleanup playbook.

## Adopt, adapt or skip

- **Adopt:** vendor the file mostly as-is into `~/.claude/skills/` through kegclaude, pinned.
- **Adapt:** port the idea into `conventions.md`, slopkit or an existing skill of ours, not the file.
- **Skip:** take nothing.

### Skills (36)

| Skill | What it does | Ours today | Verdict and why |
|---|---|---|---|
| poteto-mode | Router to 22 playbooks; spawns `poteto-agent`; holds the model defaults and autonomy rules. | superpowers skills; Bullpen run flow | **Skip.** It is a second router, its defaults exceed our caps, and its autonomy rules conflict with Bullpen. Ideas ported below. |
| setup-pstack | Detects models and writes `~/.claude/rules/pstack-models.md`. | README "Model choice" | **Skip.** It writes into `~/.claude`, and its defaults include Fable. |
| poteto-help | Points to the right pstack skill. | — | **Skip.** Only useful with the plugin installed. |
| how | Sends one read-only subagent to explain a subsystem. | Explore agent | **Adopt (candidate).** Read-only, names no models, small. |
| why | Answers "why is it like this" from commits and PRs, with citations, and marks its own inferences. | — | **Adopt (candidate).** Read-only (`git log`, `gh`), no models. Fits our "be accurate, cite evidence" rule. |
| benchmark-checklist | Seven questions to vet a measured number before reporting it. | `hyperfine` in `tools.md` | **Adopt (candidate).** No models; read-only system commands. It pairs with the lint-on-write benchmark work. |
| blast-radius | Finds what a change could break, and proves the fact that makes it safe by running code. | superpowers verification | **Adopt (candidate)**, with its arena step for big changes removed. |
| architect | Before code: trace the callers, sketch two shapes, pick one. | superpowers brainstorming, writing-plans | **Adapt.** Its "sketch two shapes, pick by ownership" step could become one Judgment line in `conventions.md`. |
| interrogate | Several reviewers try to break a diff. Only findings proven by a re-run command survive. | `code-review` plugin; Bullpen review | **Adapt.** Keep the rule "a finding needs a command that reproduces it". Drop the Fable and Gemini panel. |
| arena | N parallel attempts, a cross-vendor judge, then graft the best parts. | — | **Skip.** It needs a non-Claude judge, runs Fable, and multiplies cost. |
| swarm | N parallel workers, one report. | subagent-driven-development; Bullpen | **Skip.** Duplicate. |
| figure-it-out | Designs a phased plan for work no playbook fits. | writing-plans | **Skip.** Duplicate. |
| tdd | Failing test, then fix; skips the test when the path is unclear. | superpowers TDD; `conventions.md` tests rule | **Skip.** Ours is stricter. |
| correct | Mines repeated corrections and fixes each at the highest level that works: architecture, types, lint, tests, docs last. Keeps a rule-to-enforcer table in CLAUDE.md. | slopkit "DO INSTEAD" lints; the Bullpen "add a check that fails without the fix" rule | **Adapt.** Same idea as slopkit. Port the order (structure before prose) into `conventions.md`, not the CLAUDE.md edits. |
| no-prose | Cuts agent-facing markdown and replaces claims with lints. Prunes by blinded ablation with a cross-vendor judge. | `startup-context-audit.md` trim list | **Adapt.** The idea is what the startup audit already does. Do not let a skill delete instruction files on its own. |
| no-comments + comment-sicko agent | Strips comments; offers to encode "do not remove" comments as types or lints. | `conventions.md` "No clever tricks"; slopkit suppression handling | **Skip.** Covered, and it would second-guess lint config. |
| unslop | Numbered catalogue of AI tells in prose. | `deslopify` skill | **Adapt.** Compare its catalogue with `deslopify` and merge in what is missing. |
| technical-writing | Diátaxis, Google style, STE and Global English rules. | — | **Skip.** Its punctuation and tab rules conflict with our docs. |
| typescript-best-practices | Branded types, discriminated unions, no `as`, zod-first, `never` exhaustiveness. | `conventions.md` TypeScript; slopkit | **Adapt.** Candidate slopkit rules (no `as`, exhaustive switch), each enforced by lint, not prose. |
| recall | Rebuilds context from transcripts and MCP sources. | `handoff` skill; memory | **Skip.** It reads all transcripts and queries every MCP server. |
| reflect | Proposes skill edits from a finished session; writes forks to `~/.claude/skills/`. | Bullpen retro; memory | **Skip.** It writes into `~/.claude`. |
| show-me-your-work | Append-only TSV decision log plus a cross-vendor review of each reply. | Bullpen result JSON; slopkit `## Proof` block | **Skip.** Bullpen already records evidence, and the review needs another vendor. |
| ketchup, ketchup-video | Catch-up summaries; the video version renders an mp4. | Bullpen `plain` / `writeup` notices | **Skip.** Covered. The video needs render tools. |
| teach | Explanation built from how + why, with generated images. | — | **Skip.** The image tool is Cursor-flavoured. |
| bro, in-your-own-words, sharpen, reframe | Prompt helpers: plain restatement, goal playback, deeper prompt, expert vocabulary (reframe fetches links). | brainstorming | **Skip.** Low value. reframe fetches the web. |
| automate-me | Drafts a personal `-mode` skill from transcripts, using Cursor's `create-skill`. | — | **Skip.** It depends on Cursor, reads transcripts, writes `~/.claude/skills/` and opens a PR. |
| make-bot-ui | Web page that wakes a Grok Bot through Cursor Automations. | — | **Skip.** Cursor-only, plus `curl \| sudo sh`. |
| create-/maintain-verification-skill | Generates a project-local `verify-<app>` skill with a feature map, then audits it. | slopkit `proof`; Workbench proof format | **Skip for now.** Open question below. |
| create-/maintain-formal-verification-skill, statechart | TLA+/Lean model checking and Mermaid charts; downloads toolchains. | — | **Skip.** No current need, and it has the heaviest supply chain in the pack. |

### Principles (24)

Each is a one-rule skill with `disable-model-invocation: true`. Five bodies are cut short upstream (encode-lessons-in-structure, exhaust-the-design-space, guard-the-context-window, laziness-protocol, migrate-callers-then-delete-legacy-apis); their rule is mostly in the description.

| Principle | Overlap with `conventions.md` | Verdict |
|---|---|---|
| test-behavior-not-implementation, sequence-verifiable-units, prove-it-works | Tests rule: public interfaces, must fail without the change | **Skip.** Ours already covers these and goes further (named regression tests, one test per behaviour). |
| boundary-discipline, type-system-discipline, fix-root-causes | "Surface errors at the boundary"; no swallowed catch (slopkit) | **Skip.** Covered. |
| minimize-reader-load, model-the-domain, laziness-protocol, subtract-before-you-add | "Explicit over clever", "No clever tricks", "Consistent patterns" | **Adapt.** One Judgment line, "collapse one-caller wrappers; delete before adding", is the only gap. |
| encode-lessons-in-structure | slopkit's whole design | **Skip.** Already our practice. |
| attack-the-premise | none | **Adapt.** "After two failed fixes on one premise, test the premise" is a good one-line Judgment rule. |
| explain-the-number | none | **Adapt**, through benchmark-checklist above. |
| make-operations-idempotent, separate-before-serializing-shared-state, migrate-callers-then-delete-legacy-apis, outcome-oriented-execution, redesign-from-first-principles, foundational-thinking | none | **Skip as text.** Sound but general. Add one only when a repeated correction calls for it, per the "structure before prose" idea. |
| build-the-lever, exhaust-the-design-space, experience-first | none | **Skip.** They push toward more work per task (scripts, 2–3 prototypes), against our session-size rules. |
| guard-the-context-window | `conventions.md` sessions rule | **Skip.** Ours (fresh session) is stronger. |
| never-block-on-the-human | Bullpen "report blocked, never wait" | **Skip.** Bullpen's lifecycle already decides this, more strictly. |

### Playbooks (22, inside poteto-mode)

| Playbook | Verdict and why |
|---|---|
| investigation, bug-fix, perf-issue, refactoring | **Adapt.** Port the steps: reproduce first, binary-search the cause, baseline before a perf fix, pin behaviour before a refactor. Leave out their final "opening a PR" step. |
| feature, multi-phase-plan, prototype, hillclimb | **Skip.** brainstorming / writing-plans / subagent-driven-development cover these. |
| opening-a-pr, babysit, shipping, autopilot-full, autopilot-stack, autonomous-run | **Skip, conflict.** PRs, merges, force-with-lease, Cursor cloud agents and `/loop`. Bullpen pushes to `main` and owns long runs. The `fix-failing-ci` skill covers CI. |
| session-pickup, pause-safely | **Skip.** The `handoff` skill covers these. |
| worktree-cleanup | **Skip, security.** It deletes with no review. |
| runtime-forensics, trace-forensics, visual-parity, eval, authoring-a-skill | **Skip.** Niche, cross-vendor judge, or Cursor's `create-skill`. |

### Other parts

| Part | Verdict |
|---|---|
| `agents/poteto-agent.md` | **Skip.** Its frontmatter holds a Cursor model slug; it only exists for poteto-mode. |
| `docs/guide/` (10 chapters) | **Reference only.** Good prompting advice: "goal + a way to check it". Chapter 02's same-chat "new task" advice conflicts with our session rule. |
| `automations/benny` | **Skip.** Cursor Automations only, and not in the Claude Code copy. |

## Recommended integration shape

**(c) Port ideas.** Each item would be its own follow-up ticket. Nothing below was done in this ticket.

1. **`conventions.md` Judgment lines (protected; Kevin reviews):**
   - "After two failed fixes that share a premise, test the premise before a third."
   - "Delete before adding; collapse one-caller wrappers."
   - "A rule that can be a lint becomes a lint: structure, types, lint, test, then prose."
2. **slopkit:** check whether "no `as` casts" and "exhaustive switch on unions" (from typescript-best-practices) can be ESLint rules with a `DO INSTEAD` line.
3. **Review:** require that a review finding carries a command that reproduces it (from interrogate), for Bullpen review and the code-review plugin's use.
4. **`deslopify`:** compare against pstack's `unslop` catalogue and add the missing tells.
5. **Optional (b):** vendor `why`, `how`, `benchmark-checklist` and `blast-radius` into `~/.claude/skills/` from this SHA:
   - Strip the adapter line and Cursor names.
   - Strip blast-radius's arena step.
   - Record each in the README skills table.
   - Measure their startup cost with the method in [startup-context-audit.md](../startup-context-audit.md).

**Why not (a):** too much would need overriding for it to be safe:

- the model defaults, Fable and Gemini;
- the poteto-mode autonomy rules;
- the PR and merge playbooks;
- `setup-pstack`'s write into `~/.claude`;
- the npm, mise and `sudo` installs.

Every skill also depends on the model re-reading an adapter doc each session to translate Cursor names. That costs context, and each translation is a chance to get a name wrong. The ideas worth keeping are small and port cleanly.

## Open questions

- **API-credit routing:** this repo does not document how Bullpen or the harness routes work to API credits. Kevin to confirm whether any pstack pattern (parallel panels, arena) would change that.
- **Workbench `agent_loop` and proof format:** not in this repo. The startup audit points to an `agent_loop` doc. Compare `create-verification-skill`'s feature-map proof with it before deciding to skip that skill for good.
- **Effort setting:** `settings.json` has `effortLevel: "high"`, while README "Model choice" says Opus at medium. This conflicts with any pstack effort default either way, and was already inconsistent before this ticket.
- **Pinning a marketplace plugin:** we have not checked whether `/plugin marketplace add` can take a commit ref. Needed only if (a) is ever chosen.
