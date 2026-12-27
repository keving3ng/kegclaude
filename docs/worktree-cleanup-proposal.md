# Listing merged, clean worktrees and removing them on request

AGENTCONFIG-45. The script is `scripts/worktree_cleanup.py`, tested by `scripts/tests/test_worktree_cleanup.py`.

```sh
git -C <repo> fetch origin
python3 scripts/worktree_cleanup.py <repo> [<repo> ...]
```

Read the listing, then run the same command with `--remove`.

## Why

Finished work leaves worktrees behind: about 24 for Workbench, 24 for jonas-config and more than 20 for Bullpen on 15 December (figures from the ticket). Kevin has given standing permission to remove merged, clean ones, but there is no safe tool for it.

## What the script does

`scripts/worktree_cleanup.py` takes one or more repository paths. For each repository it reads `git worktree list --porcelain` and prints one line per worktree:

```text
== /path/to/repo
kept       /path/to/repo  [main]  main worktree
kept       /path/to/locked  [locked]  locked: in use
removable  /path/to/merged  [merged]
kept       /path/to/squashed  [squashed]  not merged into origin/main (2 commit(s) not in it); its changes are already in origin/main, probably squash-merged
kept       /path/to/uncommitted  [uncommitted]  1 uncommitted change(s)
kept       /path/to/unmerged  [unmerged]  not merged into origin/main (1 commit(s) not in it)
kept       /path/to/untracked  [untracked]  1 untracked file(s)
  1 removable, 6 kept
```

This is the output of the test fixture, with the temporary directory replaced by `/path/to`.

A worktree is **removable** only when all of these hold:

- It is not the main worktree, not bare, and its directory exists (a missing one is reported as prunable and kept).
- It is not locked (`git worktree lock`).
- Its checked-out commit is an ancestor of the remote default branch, which is read from `origin/HEAD` (for example `origin/main`). A detached HEAD is judged on its commit; the line shows `detached at <commit>`.
- `git status --porcelain --untracked-files=all` in it is empty: nothing uncommitted and no untracked file.
- It has no ignored file or folder other than the caches and dependencies `node_modules`, `.venv`, `venv`, `__pycache__`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache` and `.DS_Store`. So `.env` files, databases, build output and ignored nested repositories keep it.
- No tracked file is marked skip-worktree or assume-unchanged, which includes sparse checkouts.
- No running process visible to `lsof` has its working directory in it. If `lsof` cannot be run, the worktree is kept. Processes of other users are not visible.
- It has had no git activity for 24 hours (see "Extra safety rule" below).

Every other worktree is **kept**, and the line names every reason.

**Squash-merged branches are kept.** Their commits are not ancestors of the default branch, so they fail the merge rule. The script adds "probably squash-merged" when the branch's whole change since its fork point has the same `git patch-id` as a commit on the default branch. That check only reads.

**`--remove`** runs plain `git worktree remove <path>` for each removable worktree and prints `removed <path>` or git's refusal. Plain `git worktree remove` itself refuses a worktree with changes, untracked files or a lock, so a worktree that changes between the check and the removal is still not lost. The script never deletes a branch. It contains no force flag, and a test checks that the word does not appear in it.

**The default run changes nothing.** All git calls run with `--no-optional-locks`, so `git status` does not rewrite a worktree's index. The script does not fetch. A test takes the size and modification time of every file under the temporary repositories before and after a default run and checks they are equal. An earlier version used `git merge-tree --write-tree` for the squash check, and this test caught it touching an object file, so it was replaced by the patch-id check.

Exit code: 0 when every repository was read and every removal worked, 1 otherwise (for example when `origin/HEAD` is not set; the script then keeps every worktree of that repository and prints the fix, `git remote set-head origin --auto`).

### Extra safety rule (not in the ticket)

A Bullpen run creates a fresh worktree from `origin/main` and works in it. Until it commits or edits a file, that worktree is merged and clean, so the ticket's rules alone would call it removable while an agent is using it. The script therefore keeps a worktree whose `HEAD`, `index` or `logs/HEAD` in its git directory changed in the last 24 hours, with the reason "may be in use". `--min-idle-hours N` changes the limit; `--min-idle-hours 0` turns the rule off. Kevin to decide whether 24 hours is right.

### Tests

`scripts/tests/test_worktree_cleanup.py` uses `unittest` and the standard library only, like the other tests in `scripts/tests/`. Each test builds a bare "origin", a clone and these worktrees in a temporary directory:

| Worktree | Set up as | Expected |
|---|---|---|
| merged | One commit, pushed to `origin/main` | removable |
| unmerged | One commit, not pushed | kept, not merged |
| uncommitted | At `origin/main`, tracked file edited | kept, 1 uncommitted change |
| untracked | At `origin/main`, new file | kept, 1 untracked file |
| locked | At `origin/main`, `git worktree lock --reason "in use"` | kept, locked |
| squashed | Two commits; `origin/main` gets one commit with the same change | kept, not merged, probably squash-merged |

The tests:

- check every verdict line above, and the main worktree line;
- check that a default run leaves every file's size and modification time unchanged;
- run `--remove` and check that only the merged worktree is gone, its branch is still there, and the untracked file in the untracked worktree is still there;
- check that without `--min-idle-hours 0` the fresh merged worktree is kept as "may be in use";
- delete `origin/HEAD` and check that `--remove` removes nothing and exits 1;
- check that the script's source has no "force", `-f` or `-D`.

## Limits and open questions

- **Merged is judged against the local `origin/<default>` ref.** A repository not fetched recently shows recently merged work as unmerged (kept, so nothing is lost).
- **Squash-merge detection is a hint.** It matches when the default branch has one commit with exactly the branch's change. A squash commit edited during merge, or a branch merged in parts, is reported only as "not merged". Either way the worktree is kept, as the ticket asks.
- **Branches are left in place.** Removing a worktree keeps its branch. Deleting merged branches (`git branch -d`, never `-D`) would be a separate change. Kevin to decide.
- **Worktrees with submodules** are refused by plain `git worktree remove`; the script reports git's message and moves on.
- **24 hours of idle time** is a guess, not a measured figure.
