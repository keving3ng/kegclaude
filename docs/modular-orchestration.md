# Modular orchestration

AGENTCONFIG-54. When to move work out of an orchestrator, and when to leave it there. An orchestrator is any code that runs steps in order and decides what happens next: a supervisor, a job runner, a request handler, a release script.

## When to extract

Extract a responsibility when it changes for its own reasons: a change to it usually leaves the steps around it alone, and a change to the steps usually leaves it alone. A long file is not a reason on its own.

- **Keep the sequence visible.** The orchestrator still shows which steps run, in what order, and what happens when one fails.
- **Keep decisions there.** The new module reports or performs. It does not decide the state of the run or who has authority for it.
- **Give it narrow dependencies.** Pass the few things it uses, never the orchestrator or its whole set of dependencies. It does not import the orchestrator.
- **Change one thing.** Behaviour, public interfaces, security checks and the order of side effects stay as they were.
- **Reuse first.** Move code into a module that already owns the responsibility before adding a new one.

## Useful separation

Both are from Bullpen's coordinator supervisor, reviewed in BULLPEN-274.

- **Usage accounting** (`src/coordinator/run-usage.ts`, BULLPEN-272). Attempts, cost, tokens and the usage window change when pricing or limits change. The module takes a database, a row sink and a clock. The supervisor still starts each attempt and stops the run when the budget is spent.
- **Presentation** (`src/coordinator/presentation.ts`, BULLPEN-273). Notices, result pictures and design choices change when what Kevin sees changes. One interface takes a redactor, an uploader and two send functions. Run state and the authority to decide stay in the supervisor.

## Needless delegation

- A function or class that only passes its arguments to one other call.
- A "manager" or "service" that receives every dependency the orchestrator has, so the same code now lives in two places.
- A split by position ("the second half of the function") that no single reason would change.
- Moving the failure handling or the next-step decision into a helper, so the order of steps can only be read by opening it.
- An interface with one implementation and one caller, added only so that there is an interface.

## Where this applies and how it spreads

No line counts, no required wrappers, and no rewrite of existing code to match. Code adopts this when it changes. A repo's own instructions win where they differ.

| Who | How it gets the rule | State |
|---|---|---|
| Claude, writing, sessions with Kevin's `~/.claude` | The Judgment line in `conventions.md`, which `~/.claude/CLAUDE.md` imports | Live once the `~/code/kegclaude` checkout has this commit |
| Claude, writing, Bullpen coordinators | Only the repo's own `CLAUDE.md` and what it imports; the run's home has no `conventions.md` | Not covered yet |
| Reviewers, kegclaude | `AGENTS.md` | Live once merged |
| Reviewers, other repos with `## Code Review Rules` | The base in [code-review-rules-base.md](code-review-rules-base.md) | Each repo's section needs the new bullet copied in; none had it on 2026-12-27 |
| Codex, writing | `~/.codex/AGENTS.md` and each repo's `AGENTS.md`; neither imports `conventions.md` | Not covered yet |
| New repos | No general scaffold exists; they start from the base above when they add `AGENTS.md` | Same gap as AGENTCONFIG-49 |
| New prototypes | The `keg-protos/proto-template` starter in Bullpen's design | Unknown: the template could not be read |

The repo-by-repo check, with conflicts, exceptions and what is left, is in [modular-orchestration-coverage.md](modular-orchestration-coverage.md).
