import { noBarrelReexport } from "../../eslint/rules/no-barrel-reexport.js";
import { inRepo, ruleTester } from "./rule-tester.mjs";

const barrel = (source) => [{ messageId: "barrel", data: { source } }];

ruleTester.run("keg/no-barrel-reexport", noBarrelReexport, {
  valid: [
    { code: 'export { nav } from "./nav";', filename: inRepo("src/web/pages.ts") },
    { code: "export const nav = 1; const home = 2; export { home };", filename: inRepo("src/web/index.ts") },
    { code: 'import { nav } from "./nav"; export function render(): number { return nav; }', filename: inRepo("src/web/index.tsx") },
    { code: 'export * from "./nav";', filename: inRepo("src/web/reindex.ts") },
  ],
  invalid: [
    { code: 'export { nav } from "./nav";', filename: inRepo("src/web/index.ts"), errors: barrel("./nav") },
    { code: 'export * from "./nav";', filename: inRepo("src/web/index.ts"), errors: barrel("./nav") },
    { code: 'export * as nav from "./nav";', filename: inRepo("src/web/index.tsx"), errors: barrel("./nav") },
    { code: 'export type { Nav } from "./nav";', filename: inRepo("src/index.mts"), errors: barrel("./nav") },
    { code: 'export { nav } from "./nav";', filename: inRepo("src/web/index.js"), errors: barrel("./nav") },
  ],
});
