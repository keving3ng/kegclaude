import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { matchesAnyGlob, repoRelativePath } from "../../eslint/rules/glob.js";

const CASES_FILE = new URL("../fixtures/glob-cases.json", import.meta.url);
const { cases } = JSON.parse(readFileSync(CASES_FILE, "utf8"));

test("globs give the verdicts in the shared fixture", () => {
  for (const { glob, path, matches } of cases) {
    assert.equal(matchesAnyGlob(path, [glob]), matches, `${glob} against ${path}`);
  }
});

test("a file path becomes a forward-slash path relative to the repo root", () => {
  assert.equal(repoRelativePath("/repo", "/repo/src/web/a.ts"), "src/web/a.ts");
});
