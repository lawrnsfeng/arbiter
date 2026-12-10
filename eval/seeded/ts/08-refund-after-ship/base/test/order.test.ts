import { test } from "node:test";
import assert from "node:assert/strict";
import { Order } from "../src/order.ts";

test("pay then ship", () => {
  const o = new Order();
  o.pay();
  o.ship();
  assert.ok(o.paid && o.shipped);
});

test("ship unpaid throws", () => {
  assert.throws(() => new Order().ship());
});
