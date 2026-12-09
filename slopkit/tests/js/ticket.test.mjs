import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { hasTicket } from "../../eslint/rules/ticket.js";

const CASES_FILE = new URL("../fixtures/ticket-cases.json", import.meta.url);
const { cases } = JSON.parse(readFileSync(CASES_FILE, "utf8"));

test("ticket ids give the verdicts in the shared fixture", () => {
  for (const { prefixes, text, has_ticket: expected } of cases) {
    assert.equal(hasTicket(text, prefixes), expected, `${JSON.stringify(text)} with ${JSON.stringify(prefixes)}`);
  }
});
