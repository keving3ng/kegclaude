# Coding Conventions

Kevin does not actively review generated code. Write code that is self-evidently correct:
explicit over clever, obvious over concise, predictable over flexible.

---

## TypeScript

- Always use strict mode
- No `any` — use `unknown` + type narrowing, or define the proper type
- Prefer `interface` for object shapes; use `type` for unions, intersections, and aliases
- No non-null assertions (`!`) — use optional chaining or type guards
- Explicit return types on all exported functions
- No `@ts-ignore` or `@ts-expect-error` — fix the underlying type issue

## Imports

- Use tsconfig path aliases (`@components/`, `@lib/`, `@hooks/`, `@utils/`, etc.) over relative paths wherever the alias exists
- Import directly from the source file — no barrel re-exports (`index.ts`) that obscure origins
- Group imports: external packages → internal aliases → relative (if unavoidable)

## Functions & Components

- Small, single-responsibility functions — if a function is doing two things, split it
- Functional React components only — no class components
- Names explain intent, not implementation: `getUserById` not `fetchData`, `isEligible` not `check`
- No magic numbers or strings — extract to named constants at the top of the file or a constants module
- Early returns over nested conditionals

## Error Handling

- Use try/catch for async — never let errors silently disappear
- Surface errors at the boundary where the user or caller can act on them
- Type thrown errors where possible; at minimum log with context before re-throwing

## Testing

These rules apply to every project. Tests are code that must be maintained; keep the suite small enough to read and trust.

- **Test behaviour through public interfaces** — exercise exported functions, endpoints, CLI commands or rendered UI, not private helpers or internal state
- **One test per behaviour or branch** — no duplicates; if two tests fail for the same reason, keep one
- **Table-driven over copy-paste** — when cases differ only in inputs and expected outputs, use one parameterised test
- **No tests for trivial, framework or constant code** — skip getters, re-exports, config objects, constants, and behaviour the framework or library already guarantees
- **Regression tests name the bug they guard** — the test name or a short comment says which bug or incident it prevents
- **New tests must fail without the change they cover** — check this before keeping a test; a test that passes either way guards nothing
- **Security, regression and contract tests are never cut casually** — removing one needs a stated reason, such as the guarded code being deleted
- **Review suite size when adding many tests** — if a change adds many tests, check for overlap and trim to the behaviours that matter before committing

## Agent-Friendly Patterns

These rules exist so code can be understood and extended without reading the full file:

- **Explicit state** — mutations and side effects should be obvious from the call site
- **No clever tricks** — if it requires a comment to explain, rewrite it
- **One concept per file** — a file that imports from itself or has unrelated exports should be split
- **Flat over nested** — max 2 levels of nesting before extracting a function
- **Consistent patterns** — if the codebase does X one way, do it that way; don't introduce a new pattern without a strong reason

## Session Size

Long chats re-read their whole context on every call, so keep them small:

- **One topic per chat** — start a new chat for a new topic; Workbench tickets, documents and memories carry the state
- **Progress goes on the ticket** — a working session records progress on its ticket and messages the coordinator once, when done or blocked
- **Fresh over long** — prefer a fresh session with a short brief over reusing a very long one
