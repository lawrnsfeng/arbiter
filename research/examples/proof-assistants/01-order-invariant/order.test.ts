// Replays the trace Lean proved reachable in OrderBug.lean (refund_breaks_contract).
import { test } from "node:test";
import assert from "node:assert/strict";

const { Order } = await import(process.env.ORDER_IMPL ?? "./order.ts");

test("pay -> ship -> refund keeps a shipped order paid", () => {
  const o = new Order();
  o.pay();
  o.ship();
  try { o.refund(); } catch { /* a guard that refuses is fine */ }
  assert.ok(!o.shipped || o.paid, `shipped=${o.shipped} paid=${o.paid}`);
});
