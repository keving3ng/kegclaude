// One RuleTester for every keg rule: TypeScript parser, node:test as the runner, a fixed fake repo root.

import { describe, it } from "node:test";

import { RuleTester } from "eslint";
import tseslint from "typescript-eslint";

RuleTester.describe = describe;
RuleTester.it = it;
RuleTester.itOnly = it.only;

export const REPO_ROOT = "/repo";
export const KEG_SETTINGS = {
  root: REPO_ROOT,
  ticketPrefixes: ["BULLPEN", "BENCH"],
  timers: { allow: ["src/scheduler/**"], use_instead: "retry.withBackoff() in src/scheduler" },
};

export const ruleTester = new RuleTester({
  languageOptions: { parser: tseslint.parser, ecmaVersion: "latest", sourceType: "module" },
  settings: { keg: KEG_SETTINGS },
});

export function inRepo(relativePath) {
  return `${REPO_ROOT}/${relativePath}`;
}
