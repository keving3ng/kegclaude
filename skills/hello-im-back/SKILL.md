---
name: hello-im-back
description: Catch Kevin up after time away - progress, important things, then a list of what you need from Kevin. Use when Kevin says "hello im back", "im back", "good morning" or asks what happened while they were away.
---

# hello-im-back

Kevin has been away and wants to know where things stand and what to do next, in under a minute of reading.

Cover the work this conversation is responsible for, since Kevin's last message, including any subagents, sessions, jobs or tickets it started. If the conversation has no work of its own yet, cover recent Workbench activity and `your_actions` instead, and say that is what you did.

Check the current state before you report it: tickets, branches, deploys, running jobs. What was true when you last looked may have changed overnight. Say so when you could not confirm something. This is a read-only check; do not start new work before replying.

## The reply

1. **Progress**: what is finished and what Kevin can now use, then what is still running or half done. Outcomes, not a log of steps.
2. **Important**: anything that failed, surprised you, changed the plan, or that you decided on Kevin's behalf, with how to undo it. Leave this out if there is nothing.
3. **What I need from you**: a numbered list, the one that unblocks the most first, so Kevin can answer "1 yes, 2 the second one".
   - A decision: the question, your recommendation, and what happens either way.
   - An action: the exact link, clicks or command.

Only list what truly needs Kevin: a real choice, a sign-in, money, something public or something that cannot be undone. Do the rest yourself. If you need nothing, say "Nothing needed from you" and what you will do next.

Write for someone who has forgotten the details: say what a thing is, not just its ticket ID, and leave out file names, test counts and review notes.

When Kevin answers, carry on with the unblocked work.
