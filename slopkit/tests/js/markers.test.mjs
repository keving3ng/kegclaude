import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { findMarker } from "../../eslint/rules/markers.js";

const CASES_FILE = new URL("../fixtures/marker-cases.json", import.meta.url);
const { cases } = JSON.parse(readFileSync(CASES_FILE, "utf8"));

test("comment markers give the verdicts in the shared fixture", () => {
  for (const { text, marker } of cases) {
    assert.equal(findMarker(text), marker, JSON.stringify(text));
  }
});
