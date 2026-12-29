# Coding Conventions

Kevin makes decisions and never reviews code. Ask only when the answer changes what Kevin gets, who can see it, what it costs or what can't be undone. Say what changes and why, in words that need no memory of the ticket. Leave out file names, sizes, test results and review notes. Solve everything else yourself, and combine what is left into one question.

Since no one reads the code, write code that is self-evidently correct:
explicit over clever, obvious over concise, predictable over flexible.

Ids in brackets are checks run by `tools/slopkit/slop.py check`; its output says what to do instead. Lines under Judgment have no check.

---

## TypeScript

- Strict mode [SLOP010]
- No `any` [@typescript-eslint/no-explicit-any, @typescript-eslint/no-unsafe-assignment]
- `interface` for object shapes; `type` for unions, intersections and aliases [@typescript-eslint/consistent-type-definitions]
- No non-null assertions (`!`) [@typescript-eslint/no-non-null-assertion]
- Explicit types on exported functions [@typescript-eslint/explicit-module-boundary-types]
- No `@ts-ignore` or `@ts-expect-error` [@typescript-eslint/ban-ts-comment]

## Imports

- tsconfig path aliases over relative paths [keg/prefer-path-alias]
- No barrel re-exports [keg/no-barrel-reexport]
- Order: packages, aliases, relative [import-x/order]

## Functions & Components

- Small functions [max-lines-per-function, complexity, max-params]
- No React class components [no-restricted-syntax]
- No filler names such as `data`, `check`, `fetchData` [keg/no-vague-name]
- No magic numbers or repeated strings [@typescript-eslint/no-magic-numbers, keg/no-repeated-string]
- Early returns; at most 2 levels of nesting [no-else-return, no-lonely-if, max-depth, max-nested-callbacks]
- No reassigned parameters [no-param-reassign]
- No nested ternaries, bitwise operators or comma sequences [no-nested-ternary, no-bitwise, no-sequences]
- No oversized, self-importing or cyclic files [max-lines, import-x/no-self-import, import-x/no-cycle]
- A repo's restricted APIs go through their named replacement [keg/restricted-api]

## Error Handling

- No floating promises, no empty or swallowed catch [@typescript-eslint/no-floating-promises, @typescript-eslint/no-misused-promises, no-empty, keg/no-swallowed-catch]
- Throw `Error` objects and keep the cause [@typescript-eslint/only-throw-error, preserve-caught-error]

## Comments

- No comments or docstrings in code, tests, shell, YAML or Dockerfiles. A reason or shortcut goes on the ticket; check the code behind a justifying comment before deleting it. Exempt: shebang lines, generated or vendored files, Markdown (`docs/no-comments-rule.md` in kegclaude) [keg/no-comment, SLOP006]

## Python

The same conventions, set in `slopkit/ruff.toml` (vendored to `tools/slopkit/ruff.toml`):

- Type annotations, no `Any` [ANN001, ANN201, ANN401]
- No bare, blind or swallowed `except`; keep the cause [E722, BLE001, S110, B904]
- Small, flat functions; no magic numbers [C901, PLR0913, PLR0915, PLR1702, PLR2004]
- Absolute imports [TID252]

## Judgment

- **One responsibility per function** — if it does two things, split it. Extract a module only for a responsibility that changes on its own; order of steps and decisions stay in the caller (`docs/modular-orchestration.md` in kegclaude)
- **Names explain intent, not implementation** — `getUserById`, `isEligible`
- **Surface errors at the boundary** where the user or caller can act on them; log with context before re-throwing
- **Unknown is not empty** — a failed, partial or unreadable result shows as failed or incomplete, never as zero, none, healthy or saved; mark something sent or done only after it happened
- **Every path of a change** — for a new or changed status, write or message, handle failure, retry and restart, and every other code path that does the same job; a bug fix checks those paths too
- **Explicit state** — mutations and side effects are obvious from the call site
- **No clever tricks** — rewrite until the code needs no explanation
- **One concept per file** — split unrelated exports
- **Consistent patterns** — do X the way the codebase does; no new pattern without a strong reason
- **Delete before adding** — collapse one-caller wrappers
- **Test the premise** — after two failed fixes that share a premise, test the premise before a third
- **Review findings carry a command that reproduces them** — a failing test or a command the reader can re-run, so the finding can be checked in seconds; a finding without one is labelled unverified and does not block (format: `docs/review-finding-format.md` in kegclaude)
- **A rule that can be a lint becomes a lint** — structure, types, lint, test, then prose
- **Tests**: through public interfaces; one per behaviour or branch; table-driven when only inputs differ; none for trivial, framework or constant code; regression tests name their bug; a new test must fail without its change; security, regression and contract tests are cut only with a stated reason; trim overlap when adding many; a new test names a failure no existing test catches, else cite that test or say why none is needed; no test quotas (`docs/test-value-rules.md` in kegclaude)
- **Visual work**: before making or changing a screen, page or picture, read Kevin's design guide (Workbench `DOC-2B9950F48625`); when Kevin corrects a design, update it there, never in a repo
- **Clean up after yourself**: when a job ships, remove its worktree and every temporary clone you made, once nothing in them is uncommitted or unpushed. An unfinished worktree left idle for a few days loses its installed packages (`node_modules`, `.venv`), never its code
- **Sessions**: one topic per chat; progress goes on the ticket, with one message to the coordinator when done or blocked; a fresh session with a short brief over a very long one (a long chat re-reads its whole history every turn; in a 14-day audit four long chats were 55% of cost)
