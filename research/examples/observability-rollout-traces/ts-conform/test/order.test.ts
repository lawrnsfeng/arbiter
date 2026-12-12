import { test, after } from "node:test";
import assert from "node:assert/strict";
import { observe, dump } from "./otel-trace.ts";

const { Order } = await import(process.env.ORDER_IMPL ?? "../src/order.ts");
observe(Order, ["pay", "ship", "refund"], { paid: (o) => String(o.paid), shipped: (o) => String(o.shipped) });
after(() => dump(process.env.TRACE_OUT ?? "traces.json", ["paid", "shipped"]));

// the seeded case 08 tests (eval/seeded/ts/08-refund-after-ship)
test("pay then ship", () => {
  const o = new Order();
  o.pay();
  o.ship();
  assert.ok(o.paid && o.shipped);
});

test("ship unpaid throws", () => {
  assert.throws(() => new Order().ship());
});

test("refund after pay", () => {
  const o = new Order();
  o.pay();
  o.refund();
  assert.equal(o.paid, false);
});

// one lifecycle test that also refunds a shipped order (LIFECYCLE=1); it asserts whatever the code does
test("refund after ship", { skip: process.env.LIFECYCLE !== "1" }, () => {
  const o = new Order();
  o.pay();
  o.ship();
  try {
    o.refund();
  } catch {
    /* the fixed code refuses */
  }
  assert.equal(o.shipped, true);
});
