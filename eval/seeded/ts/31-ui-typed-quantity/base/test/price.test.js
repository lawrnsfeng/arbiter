import assert from "node:assert/strict";
import { test } from "node:test";
import { lineTotal, money } from "../public/price.js";

test("money formats cents", () => {
  assert.equal(money(1250), "$12.50");
  assert.equal(money(5), "$0.05");
});

test("lineTotal multiplies", () => {
  assert.equal(lineTotal(1250, 3), 3750);
});
