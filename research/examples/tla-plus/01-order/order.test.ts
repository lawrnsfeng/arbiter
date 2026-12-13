// The everystate counterexample (Pay, Ship, Refund) replayed through the public methods.
import { test } from "node:test";
import assert from "node:assert/strict";
import { Order } from "./order.ts";

test("a shipped order is always paid (trace Pay -> Ship -> Refund)", () => {
  const o = new Order();
  o.pay();
  o.ship();
  try { o.refund(); } catch { /* the fix refuses the call */ }
  assert.ok(!o.shipped || o.paid, `shipped=${o.shipped} paid=${o.paid}`);
});
