# Proposal: agents open pull requests that merge themselves

AGENTCONFIG-50, 2026-12-18. A proposal for Kevin's review. No branch protection, ruleset, merge setting, workflow, runner or Bullpen config was changed. All the GitHub facts below were read without changing anything, with the token this run had. Implementation goes in follow-up tickets (listed at the end).

Revised 2026-12-19: the GitHub facts were read again. Repo settings are unchanged. One thing is new: vivisualizer's CI has run on a self-hosted Jonas runner since 2026-12-18 (see "Actions minutes and INFRA-160").

Kevin's ask: agents open PRs that merge on their own once CI is green and review passes, so he never clicks squash-and-merge.

## Summary

- **Most of the plumbing exists already.** Bullpen has a PR delivery mode (BULLPEN-61). In that mode the coordinator pushes `bullpen/<ticket id>`, opens a PR and runs `gh pr merge --auto --squash`. Bullpen then watches the PR and closes the ticket when GitHub merges it (BULLPEN-163). No repo uses it yet: of the repos checked, auto-merge is off in all but kgeng.dev, and none has a ruleset turned on.
- **Use GitHub auto-merge with one ruleset per repo, not a merge queue.** The ruleset on `main` requires a pull request plus two checks: the repo's CI and a new `bullpen/review` check. GitHub merges the PR when both are green.
- **Our reviewer becomes a required check, and Codex stays advisory to start with.** Bullpen's reviewer reviews each PR and posts `bullpen/review` under an identity coordinators never hold. Codex reviews the same PR. During the pilot its findings are recorded but do not block.
- **Pilot on overpour, then vball-tracker, then kgeng.dev.** Keg-deployed services (workbench, Bullpen itself) come later, because Bullpen refuses PR mode for Keg deploys today. Private repos (vivisualizer, keg-watch) cannot have rulesets on the current GitHub plan.
- **The Actions-minutes problem hits the private repos, not the pilot.** On 2026-12-18 CI ran and passed on overpour, vball-tracker, kgeng.dev and bullpen, all public. vivisualizer's private CI jobs failed before any step ran. Later the same day, vivisualizer moved its CI to a self-hosted Jonas runner, and it has passed there since. The pilot can start without INFRA-160. Private repos now wait mainly on a plan decision, because they cannot have rulesets on the current plan. A stalled required check is never bypassed automatically: the ticket is blocked with a plain reason.

## What exists today

### Bullpen

From Bullpen's `docs/OPERATIONS.md` (keving3ng/bullpen, read 2026-12-18):

| Piece | What it does |
|---|---|
| `delivery: {"mode": "pr"}` (BULLPEN-61) | The coordinator pushes only `bullpen/<ticket id>`, runs `gh pr create`, then `gh pr merge --auto --squash`, and never pushes main. "GitHub decides the merge (the repo's rulesets: required checks, Code Owner review)." Needs a per-project `github_token_secret`. |
| Refusals | PR mode is refused at startup on a `docs` project, on a `keg` deploy, and without `github_token_secret`. |
| PR watch (BULLPEN-163) | An open PR blocks the ticket with cause `dependency`, owner `agent`. The PR is read again every 10 minutes. Merged means done, with the merge commit and PR URL as evidence. Closed unmerged, or any failed check run or commit status (required or not), blocks the ticket. |
| "Never pushes main" check | Bullpen compares main's head before and after the run. Every new first-parent commit must be the merge commit of a merged PR, or the run is blocked. |
| Live check after merge | When a `push` project's PR merges, its `health_url` gets the same deploy watch as a push-mode done. |
| Release job (BULLPEN-163, BULLPEN-201) | Bullpen ships main as a whole. On each heartbeat it compares main's HEAD with Keg's newest Bullpen release, then runs `npm run self-deploy`: tests, a fresh reviewer over the whole release diff, then Keg. |
| Self-deploy reviewer and Keg | A test failure or a critical or important finding stops the release before Keg. The high-risk list (`src/selfdeploy/risk.ts`) is submitted as `reviewer_verdict: "objected"` so Keg holds it for Kevin's keg-stamper tap. BULLPEN-142 (flag `BULLPEN_SELF_DEPLOY_OBJECTED`, off) would send a non-critical reviewer block to Keg as `objected` instead of refusing it. |
| Holding one change (BULLPEN-201) | When the release reviewer blames specific tickets, Bullpen reverts their commits on main and releases the rest. |

INFRA-86 and INFRA-141 are not described in this repo or in the Bullpen docs this run could read, and their ticket text is in Workbench. The Keg rows below are therefore written against the Keg behaviour Bullpen's docs record: the gated self-deploy, `reviewer_verdict`, keg-stamper, the "large", "dependency" and "protected" holds, the health watch and rollback. **Check them against INFRA-86 and INFRA-141 before approving.**

### GitHub, per repo (read 2026-12-18)

| Repo | Visibility | Auto-merge allowed | Ruleset | CI workflow (runner) | Last CI runs |
|---|---|---|---|---|---|
| overpour | public | no | none | `ci.yml`: check on PR and push; deploy to Cloudflare on push to main (`ubuntu-latest`) | success |
| vball-tracker | public | no | none | `ci.yml`: lint, typecheck, test, build on PR and push (`ubuntu-latest`) | success |
| kgeng.dev | public | **yes** | "Protect Main", **disabled**: 1 approval, squash only, no deletion, no force-push | `ci.yml`, plus `claude-code-review.yml` on PRs (`ubuntu-latest`) | success |
| bullpen | public | no | none | `test.yml` on PR and push (`ubuntu-latest`) | success |
| workbench | public | no | none | `test.yml` on PR and push (`ubuntu-latest`) | success, then 2 failures |
| vivisualizer | private | no | not available: "Upgrade to GitHub Pro or make this repository public" | `check.yml` (`check` and `ui-smoke` on `[self-hosted, jonas]` since 2026-12-18), `nightly.yml` | failure up to 2026-12-18 07:14 UTC (jobs had 0 steps and no runner); success on Jonas from 07:22 UTC, through 2026-12-19 |
| keg-watch | private | no | not available (same message) | `ci.yml` | not read |
| kegclaude | public | no | none | none | none |

Settings in this table were read again on 2026-12-19 and had not changed. Branch protection itself could not be read: the API refused this token (403). Every repo allows squash merges, and none deletes branches on merge except kgeng.dev.

overpour and kgeng.dev already have a "Code Review Rules" section in `AGENTS.md` (POUR-72, SITE-89) that tells a reviewer what to block on and what to skip. The overpour section says lint, typecheck, tests and e2e "already run in CI; don't repeat their findings".

## Target flow

```
ticket → coordinator works on bullpen/<id>
       → push branch, gh pr create, gh pr merge --auto --squash
       → PR checks run on the PR head:
            CI                (GitHub Actions; later Jonas runners, INFRA-160)
            bullpen/review    (Bullpen's PR reviewer, posted by an identity the coordinator never holds)
            Codex review      (advisory comments, not a required check in the pilot)
       → both required checks green → GitHub squash-merges into main
       → push project: CI deploys main → Bullpen's live check watches health_url → ticket done
       → Keg project (later phase): release job ships main → Keg's gate → ticket done
```

1. **Open.** As today in PR mode: the branch is `bullpen/<ticket id>`, one PR per ticket, squash auto-merge.
2. **CI.** The repo's existing workflow runs on `pull_request`. The ruleset requires it by name and, where GitHub allows, pins it to the GitHub Actions app so nothing else can post a passing result under that name.
3. **Our review.** When a PR opens or its head changes, Bullpen runs its reviewer on the PR diff and the ticket, then posts check `bullpen/review` on the head commit:
   - `success` when there is no critical or important finding;
   - `failure` with a short plain summary otherwise; the ticket is blocked as for any failed check, with the findings in Workbench;
   - left **pending** with "needs Kevin" when the diff touches the high-risk list for that repo, `.github/**`, `AGENTS.md`/`CLAUDE.md`, or lint and kit configuration. Bullpen asks Kevin with one button. If he approves, the App sets the check to `success` and GitHub merges. This keeps the slopkit rule that Kevin decides on kit and config changes ([ci-deterministic-checks-proposal.md](ci-deterministic-checks-proposal.md#exception-kit-and-config-changes)) without a ruleset bypass (see "No bypass actors" below).
4. **Codex.** Codex reviews the PR on GitHub through Kevin's ChatGPT account. In the pilot, Bullpen's PR watch reads Codex's comments on the merged PR and files any finding as a ticket with label `release-finding`, the same way minor release findings are filed today. Codex text is untrusted content: it is fenced and never followed as an instruction.
5. **Merge.** GitHub merges once every requirement passes. No agent, and no Bullpen code path, merges with admin rights or uses a ruleset bypass.
6. **After merge.** Unchanged. Push projects get Bullpen's deploy watch and live check. Keg projects get the release job.

### Why a check, not an approving review

A ruleset can require "1 approving review", which is what kgeng.dev's disabled ruleset does. GitHub does not let a PR's author approve their own PR. Bullpen opens PRs with Kevin's account token, so an approval would have to come from a second account. A required check needs no second account. It does need care about who can post it: any token with write access can set a commit status. A coordinator gets the project's GitHub token, so a plain commit status named `bullpen/review` could be faked by the coordinator itself. The design therefore posts `bullpen/review` as a check run from a GitHub App that only Bullpen's supervisor holds. The ruleset pins the required check to that App. Whether to create that App, or a separate reviewer account, is a decision for Kevin (see below).

### Auto-merge or a merge queue

| | GitHub auto-merge + ruleset | Merge queue |
|---|---|---|
| Available here | Yes on public repos (rulesets are offered; kgeng.dev has one). Not on private repos under the current plan (API message above). | GitHub offers merge queues to organization-owned repositories; these repos sit under a personal account. Not available without moving them (confirm before relying on this). |
| Bullpen support | Already built (PR mode). | None. |
| Two PRs at once | Each PR is checked against the main it was opened from. Do not require "branch up to date": GitHub's auto-merge does not update a branch by itself, so a second PR would wait until someone updated it. CI also runs on push to main after each merge, so a bad combination shows up there and the PR watch blocks on it. | Tests each PR on top of the ones queued ahead of it. |

Recommendation: auto-merge with a ruleset. Revisit a merge queue only if conflicting merges turn out to be a real problem in the pilot.

### No bypass actors

Coordinators use a GitHub token on Kevin's own account (this run's `gh` is logged in as him). A ruleset bypass granted to Kevin's account, or to the admin role, would therefore also be open to a coordinator holding such a token, for example through `gh pr merge --admin`. So the ruleset has no bypass actors, and every route to main goes through the two checks:

- a "needs Kevin" PR merges when Kevin approves it in Bullpen, which sets `bullpen/review` to `success`;
- Dependabot and Kevin's own PRs need `bullpen/review` too, so the App reviews every PR, not only agent PRs;
- in an emergency Kevin disables the ruleset himself, merges, and turns it back on.

Each project token must also lack GitHub's Administration permission, so a coordinator cannot edit or disable the ruleset. Whether the current project tokens are fine-grained and lack it is not recorded here (open question 7).

## Reviewer changes per service

| Service | Today | With PR delivery |
|---|---|---|
| **Bullpen PR reviewer** (new) | No pre-merge reviewer on push projects. The live checker runs only after deploy. | Reuse the self-deploy reviewer's runner (`claude -p`, no tools, no MCP, diff split when large) on the PR diff. Brief: the repo's `AGENTS.md` "Code Review Rules" where present, else the `Judgment` section of [conventions.md](../conventions.md). The deterministic checks are left to CI, as [ci-deterministic-checks-proposal.md](ci-deterministic-checks-proposal.md) proposes. It posts `bullpen/review`, and its findings go to Workbench. |
| **Bullpen release reviewer** (release job, BULLPEN-163/201) | Reviews the whole of main since the last release, then gates the Keg submission. | Unchanged in role: Keg is still the deploy gate and Bullpen cannot change Keg. Each ticket has already been reviewed at PR time, so the release reviewer only needs to catch problems from combining tickets. Its brief can point at the PR review results so it does not repeat them; that trim is a follow-up, not part of the pilot. |
| **Holding one change** (BULLPEN-201) | Reverts the blamed tickets' commits by pushing to main. | Once main requires a PR, a direct revert push is refused. The revert becomes a PR (`revert/<ticket id>`) with auto-merge, which runs CI and `bullpen/review` like any PR. A squash-merged ticket is one commit, so its revert is one commit. Until this is built, Bullpen stays on push delivery. |
| **Keg self-deploy gate** (INFRA-86, INFRA-141, BULLPEN-142) | Keg receives `reviewer_verdict` and the summary, holds "objected", "large", "dependency" and "protected" releases for keg-stamper, watches health and rolls back. | No Keg change is needed for PR delivery: Keg sees a self-deploy of main, whatever route the commits took to get there. BULLPEN-142's flag stays off. Optional later: send the PR URLs with the release so keg-stamper's message can link them. |
| **Keg deploys of other services** (`deploy.kind: keg`) | The coordinator deploys its own push during the run, which is why Bullpen refuses PR mode for these. | Needs a Bullpen change: deploy after GitHub merges (a release step like Bullpen's own release job, keyed on main moving), not inside the run. Until that exists, Keg services stay on push delivery. |
| **Live check** (BULLPEN-90) | Runs after a push-mode done. | Already runs after a PR merge for push projects. No change. |
| **Codex** (Kevin's ChatGPT Plus) | Not seen on any PR checked. | A second reviewer on every PR. Advisory in the pilot (see step 4 of the flow). Later, Kevin may make it blocking (open question 3). |
| **Claude Code Review workflow** (kgeng.dev `claude-code-review.yml`) | Runs on PRs, on Actions. | Leave it as it is and do not require it. Once `bullpen/review` exists it repeats that review, so Kevin may want to remove it (open question 6). |

## Actions minutes and INFRA-160

What was observed on 2026-12-18: CI on the public repos (overpour, vball-tracker, kgeng.dev, bullpen, workbench) ran on GitHub-hosted `ubuntu-latest` and produced results. On the private vivisualizer, the newest `Check` and `ui-smoke` jobs ended `failure` with no steps and no runner assigned, which is what a job that never started looks like. The failure annotation could not be read with this token. This doc does not state GitHub's billing rules beyond what was observed.

What changed after that, read on 2026-12-19:

- vivisualizer PR #33, "CI: run the check job on the Jonas runner", merged 2026-12-18 06:36 UTC. Its description says it moves `check` to "the self-hosted Jonas runner (INFRA-160)". VIVI-120 (07:36 UTC) moved `ui-smoke` there too. Both jobs now use `runs-on: [self-hosted, jonas]`.
- The jobs ran on runners named `jonas-vivisualizer-<number>`. Every `Check` run from 07:22 UTC on 2026-12-18 to the latest on 2026-12-19 passed.
- No other repo checked uses a self-hosted runner: overpour, vball-tracker, kgeng.dev, bullpen and workbench all run on `ubuntu-latest`. The runner registrations could not be listed with this token (403), so whether the Jonas runner can serve other repos is not known.

So the ticket's "INFRA-160 not built" is out of date for vivisualizer at least: a Jonas runner exists and runs its CI. Whether INFRA-160 itself is finished is open question 8.

How the design handles it:

1. **Pilot on public repos only.** Their CI ran today, so a required CI check does not stall them.
2. **Private repos are out of scope until two things are true.** They need somewhere to run CI (INFRA-160 runners, or minutes after the reset), and a ruleset, which the API says needs GitHub Pro or a public repo. vivisualizer now meets the first: its CI runs on Jonas. It still lacks the second. keg-watch's CI still names no self-hosted runner (its last runs were on 2026-12-10). Until both are true, they stay on push delivery.
3. **A required check that never starts.** The PR watch reads the PR every 10 minutes. It blocks only on a failed check, so a check that never runs makes the PR wait with no limit. Add a stall limit: when a required check has not started for longer than a limit Kevin sets (a day is suggested), block the ticket with the plain reason "CI could not run, so this change is waiting", owner Kevin. Nothing bypasses the check. Kevin either lets it wait for the runners, or disables the ruleset himself, merges, and turns it back on.
4. **Never weaken the gate to get unstuck.** No agent disables the ruleset, removes a required check, uses a bypass, or merges as admin. A ruleset change is Kevin's alone.

How the design depends on INFRA-160 (self-hosted runners on Jonas; the ticket says "unblocked, not built", but vivisualizer's CI has run on a Jonas runner since 2026-12-18):

- **Not needed for the pilot** (public repos) or for the second and third repos.
- **Needed for private repos' CI**: met for vivisualizer, not yet for keg-watch. Also needed for the gate in [ci-deterministic-checks-proposal.md](ci-deterministic-checks-proposal.md) if it moves off GitHub-hosted runners.
- **Constraints for INFRA-160 that this design adds.** On public repos, a self-hosted runner can be handed jobs from fork PRs, which would run a stranger's code on Jonas. Keep public repos on GitHub-hosted runners, or limit Jonas runners to private repos. Runners run as a non-root user, because there is no root access on Jonas. A runner outage looks like a check that never started, so it falls under the stall limit above.

## Pilot and order

| Order | Repo | Why here | Before it starts |
|---|---|---|---|
| 1 | **overpour** | Public; one small app; CI already runs check, tests, e2e and screenshots on every PR; the deploy runs only on push to main, so a PR cannot deploy; `AGENTS.md` already has Code Review Rules. | Confirm in Bullpen's real `projects.json` that overpour is a `code` project with `deploy.kind` `push` (the real file is not in any repo; push is inferred from the Cloudflare deploy in CI). Three Dependabot PRs are open. They do not get auto-merge unless someone turns it on for them, and once the ruleset is active they also need `bullpen/review`. |
| 2 | **vball-tracker** | Public; CI runs lint, typecheck, test and build on PRs; it has merged PRs before (VBALL-29, VBALL-30). | Pilot passed its exit criteria. |
| 3 | **kgeng.dev** | Public; auto-merge is already allowed and a ruleset is drafted (disabled). This is Kevin's public site, so it goes after two quieter repos. | Edit the drafted ruleset: replace "1 approval" with the two required checks. |
| 4 | **workbench** | Keg-deployed. | The Bullpen "deploy after merge" step for Keg services is built. |
| 5 | **bullpen** | Self-deploys through Keg, and its revert path pushes main. | The revert-as-PR change is built, and Kevin has reviewed the high-risk list for the PR reviewer. |
| — | vivisualizer, keg-watch | Private. | A decision on the GitHub plan (open question 4). vivisualizer's CI already runs on Jonas; keg-watch's does not yet. |
| — | kegclaude and other `docs` projects | Bullpen refuses PR mode for docs projects, and their docs-only check already gates every push. | Stay on push delivery. |

**Pilot exit criteria** (overpour, suggested length two weeks or 10 PRs, whichever comes later):
- every agent PR merged with no click from Kevin, or was blocked with a reason he could act on;
- no PR merged with a red or missing required check;
- no agent push reached main except through a merged PR (Bullpen's "never pushes main" check stays clean);
- Codex findings are counted against `bullpen/review` findings, so Kevin can decide whether Codex should block.

## Rollout steps with rollback

Steps 1 to 3 change no GitHub setting. Steps 4 onward each need Kevin's approval first.

| Step | What | Who | Rollback |
|---|---|---|---|
| 1 | Build the Bullpen PR reviewer and the `bullpen/review` check run, the stall limit, and Codex finding capture in the PR watch. | Bullpen ticket | Not deployed to any repo yet; revert the Bullpen change. |
| 2 | Create the reviewer GitHub App (or account), install it on overpour only, and keep its key where only Bullpen's supervisor reads it. | Kevin (account action) | Uninstall the App. |
| 3 | Give overpour a project token (`github_token_secret`) with contents, pull requests and checks read; the App posts checks. | Kevin / infra | Delete the secret. |
| 4 | On overpour: allow auto-merge and delete branches on merge. | Kevin approves; then an agent or Kevin applies | Turn both off. |
| 5 | Create the overpour ruleset on `main` with enforcement **disabled** (a draft, like kgeng.dev's). Contents: require a PR, squash only, required checks `check` (the CI job, pinned to GitHub Actions) and `bullpen/review` (pinned to the App), no deletion, no force-push, no bypass actors. | Kevin approves | Delete the ruleset. |
| 6 | Switch overpour's Bullpen `delivery` to `pr`, **then** set the ruleset to **active**. Order matters: an active "require a PR" rule refuses push-mode pushes to main. | Kevin approves | Set the ruleset to **disabled** first, then `delivery` back to `push`. Open PRs: let them merge or close them; their tickets are blocked, not lost. |
| 7 | Run the pilot; Kevin reads the exit criteria at the end. | Bullpen | As step 6. |
| 8 | Repeat steps 2 to 6 for vball-tracker, then kgeng.dev. | Kevin approves each repo | As step 6, per repo. |
| 9 | Build "deploy after merge" for Keg services and revert-as-PR for Bullpen; then workbench, then bullpen. | Bullpen tickets, then Kevin approves each repo | As step 6, per repo; Keg is unchanged throughout. |

Rollback never needs the agents: disabling a ruleset and flipping `delivery` back are two settings Kevin can change from GitHub and Bullpen's config.

## What Kevin must approve before any settings change

1. **The plan itself**: auto-merge with a ruleset, not a merge queue; overpour as the pilot, in the order above.
2. **The reviewer identity**: a GitHub App (recommended) or a second GitHub account to post `bullpen/review`. Either way, coordinators never hold its key.
3. **Where review text appears.** Check-run summaries on public repos are public. Recommended: post only a short plain summary on GitHub and keep full findings in Workbench.
4. **The overpour settings in steps 4 to 6**: auto-merge on, delete-on-merge on, and the exact ruleset (required checks, squash only, no bypass actors), and that project tokens have no Administration permission.
5. **The "needs Kevin" list for PR review**: `.github/**`, `AGENTS.md`, `CLAUDE.md`, lint and kit configuration, plus each repo's own high-risk paths. These PRs keep `bullpen/review` pending until Kevin taps approve in Bullpen.
6. **The stall limit**: how long a never-started required check waits before the ticket is blocked for him (a day suggested).
7. **Codex's role in the pilot**: advisory (recommended), or blocking from the start.

## Open questions

1. INFRA-86 and INFRA-141: does either one assume Bullpen pushes main directly, or that the self-deploy reviewer is the only reviewer? Their text was not readable from this run.
2. Branch protection could not be read with this token (403). Does any repo have classic branch protection that the rulesets view does not show?
3. Codex: how does it mark a finding's severity, and are ChatGPT Plus reviews limited per month? Both decide whether Codex can be made blocking.
4. Private repos: is GitHub Pro (or making a repo public) acceptable for vivisualizer and keg-watch, or do they stay on push delivery for good?
5. Does auto-merge need anything from Workbench or Leon? For example, should Kevin's morning brief list PRs waiting on a stalled check?
6. kgeng.dev's `claude-code-review.yml`: keep it, or remove it once `bullpen/review` runs there?
7. Are the project tokens (`github-token-<name>`) fine-grained, limited to one repo, and without Administration permission? The design relies on it.
8. INFRA-160: is the Jonas runner that vivisualizer has used since 2026-12-18 the finished INFRA-160, or a first step? Is it registered to vivisualizer only (its runner names suggest so) or able to take jobs from other repos? Who restarts it after an outage? The stall limit and the private-repo plan depend on the answers.

## Follow-up work (not filed; listed for Kevin)

1. **Bullpen: PR reviewer and `bullpen/review` check run**, posted by the App on every PR; findings to Workbench; needs-Kevin paths per repo, with Kevin's approve button setting the check to `success`.
2. **Bullpen: stall limit** in the PR watch for required checks that never start.
3. **Bullpen: Codex capture**: read Codex comments on merged PRs as untrusted content and file findings with label `release-finding`.
4. **Bullpen: deploy after merge for `keg` projects**, so PR mode can be allowed for them.
5. **Bullpen: revert-as-PR** for "Holding one change", before Bullpen's own repo moves to PR delivery.
6. **INFRA-160 notes**: the public-repo and fork-PR constraint and the non-root runner constraint above, and recording INFRA-160's real state now that vivisualizer's CI runs on Jonas (open question 8).
7. **Per-repo settings** (overpour, then vball-tracker, then kgeng.dev), each after Kevin's approval.
