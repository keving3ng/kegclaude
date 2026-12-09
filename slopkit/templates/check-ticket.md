# Check ticket template

File with `work_type: planned`, labels `slop-proof` and `correction-check`,
idempotency key `check-<repo>-<mistake-slug>`. Search label `correction-check` first.

```
Title: Check: <mistake class in one line>
Source: <reviewer or Kevin, date, link or ticket id, the finding quoted>
Mistake class: <the general pattern, not this one instance>
Known instances: <paths>
Layer: type/API | lint | test | runtime guard, and why not the layer above
Check: <rule id or test name>, what it matches
Message: <one or two sentences telling the agent what to do instead> (<this ticket id>)
Scope: this repo (slop.config.json entry) | kit (two or more repos would hit it)
Acceptance: check fails at <pre-fix sha> and passes at the fix; existing instances fixed or added
  with `baseline --add-rule` plus a cleanup ticket; no new prose rule.
```
