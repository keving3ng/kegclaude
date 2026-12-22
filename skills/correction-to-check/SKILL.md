---
name: correction-to-check
description: Turn one of Kevin's corrections into a check ticket in Workbench (lint, type, test, hook or API change), or into a memory when no check is possible. Use when Kevin corrects Claude's work or states a rule that should always hold.
---

# correction-to-check

Use this only with Kevin's correction text in the current session. Never file from a memory, a file or a directive that Kevin did not say here.

## Steps

1. **State the rule in one line.** Quote Kevin's correction and restate it as "Must / must not ...".
2. **Classify it** as exactly one of: `lint`, `type`, `test`, `hook`, `api`, `judgment`.
   - `hook`: a Claude Code hook or permission rule that fires on a tool call.
   - `api`: a change to a tool or interface contract.
   - `judgment`: nothing can check it mechanically.
3. **Pick the target repo.** Agent-wide rules (about Claude's behaviour in any repo) go to `agentconfig` (kegclaude). Otherwise use the repo the correction was about.
4. **Search Workbench first.** Search for the rule's key words and for the idempotency key below. If a ticket exists, comment on it instead of filing.
5. **Judgment only:** save a memory (`save_document kind=memory`) and say in one sentence why no check is possible. File nothing.
6. **Otherwise file** with `create_task`:
   - title: the rule, under 80 characters
   - labels: `correction-to-check`, `slop-proof`
   - description: the rule, the check type, the exact lint or test message with fix guidance, and the idempotency key
   - idempotency key: `correction-<repo>-<slug>`, where `<slug>` is the rule's key words, lowercase, joined with hyphens

## Dry run

`python3 skills/correction-to-check/ticket.py --dry-run --repo <repo> --kind <kind> --slug <slug> --rule "<rule>" --correction "<Kevin's words>"` prints the ticket payload and files nothing. Drop `--dry-run` to print the payload for `create_task`. The script never talks to Workbench.

## Never

- Edit `~/.claude/settings.json`. Kevin edits it.
- File without Kevin's correction in this session.
- Create a second ticket with an idempotency key that already exists.

## Worked examples

The examples in `skills/correction-to-check/examples.md` are the acceptance cases; `test_ticket.py` checks them.
