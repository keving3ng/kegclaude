// Settings for the boundary rules, taken from the shared fixture so the rules and the semantics tests agree.

import { readFileSync } from "node:fs";

import { KEG_SETTINGS } from "./rule-tester.mjs";

const CASES_FILE = new URL("../fixtures/boundary-cases.json", import.meta.url);
const cases = JSON.parse(readFileSync(CASES_FILE, "utf8"));

export const BOUNDARY_SETTINGS = {
  ...KEG_SETTINGS,
  layers: cases.layers,
  aliases: cases.aliases,
  restrictedApis: cases.restricted_apis,
  unassignedFiles: "error",
};

export function withSettings(overrides) {
  return { keg: { ...BOUNDARY_SETTINGS, ...overrides } };
}
