# slopkit: no `as` casts, exhaustive switch on unions

AGENTCONFIG-39, 2026-12-18. From the pstack research note ([pstack-research.md](pstack-research.md), typescript-best-practices row and "Recommended integration shape" item 2), approved by Kevin 2026-12-14.

This run could change documentation only. Every step of the ticket's acceptance is a change to slopkit code, its JSON data, its tests or `conventions.md` (which `slopkit/tests/test_conventions.py` keeps in step with the enabled rules). None of it is done. This doc is the build spec for a run that is allowed to change code.

## The two rules

| Convention | ESLint rule (typescript-eslint) | Setting to use |
|---|---|---|
| No `as` type assertions, except `as const` | `@typescript-eslint/consistent-type-assertions` | `assertionStyle: "never"` |
| A `switch` on a union handles every member | `@typescript-eslint/switch-exhaustiveness-check` | see open question 2 |

Both rule names come from the ticket. Their option names and behaviour have **not** been checked against the pinned typescript-eslint 8.75.0 (`slopkit/versions.json`): `slopkit/node_modules` is not installed in this worktree. The building run must confirm, with a test, that:

- `assertionStyle: "never"` reports `value as Foo` and `<Foo>value`, and does **not** report `as const`;
- the switch rule reports a `switch` on a union that leaves a member out.

## Where each piece goes

Paths are relative to the repo root. Each item follows the "Change the kit" list in [slopkit/README.md](../slopkit/README.md).

1. **Enable the rules.** Add both to `typeSafetyRules` in `slopkit/eslint/convention-rules.js`, as `ERROR` like every other rule there. `slopkit/eslint/index.js` extends `tseslint.configs.strictTypeChecked`; whether that preset already turns either rule on, and with which options, is unchecked. Set them explicitly either way.
2. **DO INSTEAD lines.** Add both ids to `slopkit/guidance.json`. `slopkit/tests/test_guidance.py` requires an entry for every enabled rule that names the fix and never a way to hide the finding. Proposed text:
   - `@typescript-eslint/consistent-type-assertions`: "Do not assert the type. Narrow the value with a type guard, give it the right type where it is created, or parse outside data from `unknown`. `as const` is allowed."
   - `@typescript-eslint/switch-exhaustiveness-check`: "Add a `case` for each missing member of the union. Do not add a `default` to hide them; a new member must fail here."
3. **Tests showing each rule fire.** Both are core typescript-eslint rules, not `keg/*` rules, so the `slopkit/tests/js/*.test.mjs` RuleTester files do not fit. Add one file per rule under `slopkit/tests/fixtures/ts-project/src/violations/` and list it with its rule in `slopkit/tests/fixtures/ts-project/expected-violations.json`. `slopkit/tests/test_eslint_config.py` then checks that each file reports exactly that rule, and fails when a rule the kit sets has no violation file. Put the `as const` case in a file that is not listed, so it must report nothing.
4. **`conventions.md` bullets.** Under `## TypeScript`, add:
   - `No type assertions (`as`), except `as const` [@typescript-eslint/consistent-type-assertions]`
   - `A switch on a union handles every member [@typescript-eslint/switch-exhaustiveness-check]`

   Add a matching entry for each to `slopkit/conventions-map.json` in the same change, or `test_conventions.py` fails.
5. **Version.** Bump `kit_version` in `slopkit/versions.json` and `version` in `slopkit/eslint/package.json` together.

## Existing repos' baselines

`slopkit/repos.json` lists no repos (`"repos": []`), so kegclaude records no adopted repo whose `slop-baseline.json` would need the new rules. The slopkit README says bullpen, workbench and vivisualizer copies were used to test the adoption steps; whether any of them carries the kit on its main branch today is not recorded here. When a repo takes the new kit, it runs `slop.py baseline --add-rule RULE` for each rule (see "Upgrade the kit" in the slopkit README) and posts the new counts on its ticket.

## Open questions

1. **`conventions.md` is already over its size test.** `test_conventions.py` caps the file at 66 lines and 3889 bytes (`MAX_LINES`, `MAX_BYTES`). On 2026-12-18 it is 67 lines and 4825 bytes, after doc-only tickets added lines. Two more bullets make it longer. Kevin decides: raise the cap, or trim other lines first.
2. **`default` in a switch.** Should a `default:` branch count as handling the rest of a union? Counting it lets a new union member slip through silently, which is what the rule is for. The proposed DO INSTEAD line assumes it does not count; the option that controls this must be confirmed against 8.75.0.
3. **Assertions that have no clean replacement**, such as narrowing in test code or DOM lookups. There are no inline suppressions in slopkit, so any exception would have to be a config block (for example for test files). None is proposed; decide after the first baseline counts are in.
