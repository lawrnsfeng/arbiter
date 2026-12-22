import assert from "node:assert/strict";
import { test } from "node:test";

import { capture, PaymentDeclined, receiptLine } from "../src/billing.ts";
import type { Gateway } from "../src/gateway.ts";
import { Order } from "../src/orders.ts";

function fakeGateway(ok = true): Gateway & { captured: [string, number][] } {
  const captured: [string, number][] = [];
  return {
    captured,
    capture(ref, cents) {
      captured.push([ref, cents]);
      return ok;
    },
  };
}

test("capture records the amount", () => {
  const gw = fakeGateway();
  capture("o-1", 1250, gw);
  assert.deepEqual(gw.captured, [["o-1", 1250]]);
});

test("a declined capture throws", () => {
  assert.throws(() => capture("o-2", 900, fakeGateway(false)), PaymentDeclined);
});

test("receipt line", () => {
  assert.equal(receiptLine(new Order("o-3", 400)), "o-3: 4.00 (due)");
});
