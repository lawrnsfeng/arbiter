import { test } from "node:test";
import assert from "node:assert/strict";
import { Store } from "../src/cache.ts";

test("put over maxEntries evicts", () => {
  const s = new Store<number>(1);
  s.put("a", 1);
  s.put("b", 2);
  assert.equal(s.get("a"), undefined);
  assert.equal(s.get("b"), 2);
});
