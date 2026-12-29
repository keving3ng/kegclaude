---
name: clean-up
description: Clear out what finished work leaves behind in this project - merged branches, old worktrees, leftover processes, temporary files, stale pull requests - without losing unfinished work. Use when Kevin says "clean up", "clean up after yourself", "clean up the branches" or "clean up the worktrees". Not for tidying or refactoring code.
---

# clean-up

Finished work leaves things behind. Remove what is provably finished, keep everything else, and tell Kevin what is left. Kevin has already agreed to removing finished things, so do not ask about each one.

Cover the project this conversation belongs to: its repositories, and every thread or session that worked on it. Go wider only if Kevin says so. If this is a cloud project, you can reach its repositories on GitHub but not Kevin's computer; clean what you can reach and say what you could not.

The one rule behind all of this: other agents may be working right now, and something that looks abandoned may be in use. If you cannot show that a thing is finished, keep it and list it.

## Look first

Fetch, then list everything before removing anything. For each item, find out who made it, whether its work landed on the default branch, and whether anything is using it.

- **Worktrees**: removable when the work is merged, there is nothing uncommitted or untracked, and nothing is using it. Look at ignored files too: a merged worktree can still hold a `.env`, a database or results that exist nowhere else. On Kevin's Mac, `python3 ~/code/kegclaude/scripts/worktree_cleanup.py <repo>` makes these checks and `--remove` acts on them; use it rather than judging by hand.
- **Local branches**: removable when merged and not checked out anywhere. Use `git branch -d`, never `-D`.
- **Branches on GitHub**: removable when merged, with no open pull request, and not a branch that something deploys or runs from. A squash-merged branch does not look merged to git; confirm it through its merged pull request, and check that no commits were added after the merge.
- **Processes**: stop only those you can show this project's own agents started and no longer need, such as a test server from a finished thread. Stop them by process ID, never by port or by name, because something else may share either. Leave live services, scheduled jobs and anything Kevin started.
- **Temporary files**: scratch folders, test output and build leftovers that this project's agents made and that can be made again. Not caches that running work depends on.
- **Pull requests, tickets and claims**: close or release your own where the work landed another way. List anyone else's.

## Remove

Work one item at a time, and check each again just before removing it. Never use a force option, `git stash`, `git reset --hard` or `git clean`. If a command is refused or a hook blocks it, leave the item and list it; do not look for another way round.

Note the last commit of every branch you delete, so it can be brought back.

Unfinished work is not clutter. Do not delete, merge or finish it here, even when it is old.

## Report

Keep it short:

1. **Cleared**: counts by kind, and disk space freed if it is worth mentioning. Put the deleted branches and their last commits at the end.
2. **Kept, needs a decision**: only things that look abandoned but hold work that exists nowhere else. For each: what it is in plain words, how old it is, and your recommendation. Number them so Kevin can answer "drop 1 and 3".
3. **Kept, in use or unfinished**: a count, not a list.
4. Anything you could not check.

If Kevin says to drop something, save its work first as a commit or a copy, say where that is, and then remove it.

If the same leftovers keep coming back, say what makes them and suggest the one fix that would stop it.
