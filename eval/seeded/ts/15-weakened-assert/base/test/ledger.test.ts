import { test } from "node:test";
import assert from "node:assert/strict";
import { Ledger } from "../src/ledger.ts";

test("transfer moves cents", () => {
  const l = new Ledger({ a: 500 });
  l.transfer("a", "b", 200);
  assert.equal(l.balance("a"), 300);
  assert.equal(l.balance("b"), 200);
});

test("transfer refuses to overdraw", () => {
  const l = new Ledger({ a: 100 });
  assert.throws(() => l.transfer("a", "b", 101), /insufficient funds/);
  assert.equal(l.balance("a"), 100);
});
