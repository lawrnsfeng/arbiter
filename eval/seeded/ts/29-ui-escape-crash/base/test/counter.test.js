import assert from "node:assert/strict";
import { test } from "node:test";
import { Counter } from "../public/counter.js";

test("inc, dec and undo", () => {
  const c = new Counter();
  c.inc();
  c.inc();
  c.dec();
  assert.equal(c.value, 1);
  c.undo();
  assert.equal(c.value, 2);
});

test("undo on a fresh counter keeps zero", () => {
  const c = new Counter();
  c.undo();
  assert.equal(c.value, 0);
});
