import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import {
  aliasFor,
  importVerdict,
  isAllowedHere,
  layerOf,
  layerOfImport,
  moduleMatches,
  resolveImport,
} from "../../eslint/rules/boundaries.js";

const CASES_FILE = new URL("../fixtures/boundary-cases.json", import.meta.url);
const cases = JSON.parse(readFileSync(CASES_FILE, "utf8"));
const { layers, aliases } = cases;

test("a file belongs to the first layer that matches it", () => {
  for (const { path, layer } of cases.layer_of) {
    assert.equal(layerOf(path, layers)?.name ?? null, layer, path);
  }
});

test("relative and alias imports resolve to repo paths, packages to null", () => {
  for (const { from, specifier, target } of cases.resolve_import) {
    assert.equal(resolveImport(from, specifier, aliases), target, `${specifier} from ${from}`);
  }
});

test("an import is allowed, denied or unassigned", () => {
  for (const { from, target, verdict } of cases.import_verdicts) {
    const targetLayer = target === null ? null : layerOfImport(target, layers);
    assert.equal(importVerdict(layerOf(from, layers), targetLayer), verdict, `${from} -> ${String(target)}`);
  }
});

test("a path takes the alias with the longest target", () => {
  for (const { target, alias } of cases.alias_for) {
    assert.equal(aliasFor(target, aliases), alias, target);
  }
});

test("a restricted module matches itself and its subpaths", () => {
  for (const { match, source, matches } of cases.module_matches) {
    assert.equal(moduleMatches(match, source), matches, `${match} against ${source}`);
  }
});

test("a restricted API is allowed only under only_in", () => {
  for (const { id, file, allowed } of cases.allowed_here) {
    const entry = cases.restricted_apis.find((candidate) => candidate.id === id);
    assert.equal(isAllowedHere(entry, file), allowed, `${id} in ${file}`);
  }
});
