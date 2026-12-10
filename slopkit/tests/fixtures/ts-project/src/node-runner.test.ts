import assert from "node:assert/strict";
import { describe, it, test } from "node:test";

interface Store {
  load(id: string): Promise<string>;
}

// A test double implements an async interface without awaiting anything.
const store: Store = {
  async load(id) {
    return `row ${id}`;
  },
};

test("load returns the row", async () => {
  assert.equal(await store.load("a"), "row a");
});

describe("store", () => {
  it("is defined", () => {
    assert.ok(store);
  });
});
