# Worked examples

Each row is an acceptance case for `test_ticket.py`.

| # | Kevin's correction | Kind | Repo the check lives in | Slug | Expected outcome |
|---|---|---|---|---|---|
| 1 | "Don't use `git branch -D`; `-d` is the cleanup command." | hook | agentconfig (kegclaude) | never-use-git-branch-d | Payload for agentconfig; the guard ticket already covers this, so comment there |
| 2 | "Backlog means no agent first pass. Filed work is wanted, so start it ready." | test | bench (workbench) | backlog-means-no-first-pass | Payload for bench; BENCH-91 already enforces the default, so comment there |
| 3 | "Scripts for me run only the remaining steps; no 'answer N' prompts." | judgment | none | n/a | No ticket; save a memory (the script refuses) |
| 4 | "No code comments in any repo." | lint | agentconfig (kegclaude) | no-code-comments | Payload for agentconfig; AGENTCONFIG-47 already exists, so comment there |

Example 3 comes from the memory `feedback_scripts_no_skip_prompts`. Example 2 comes from the memory `feedback_backlog_ready`. Example 1 comes from the memory `feedback_worktree_cleanup`. Example 4 is a convention in `conventions.md`. Directive #18 (BULLPEN-79) is not used here: its text is not in this session.
