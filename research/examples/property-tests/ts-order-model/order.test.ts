// Model-based test of Order, one fast-check command per action of the state gate's Order machine
// (tests/test_statecheck.py order()). MACHINE=08|09 IMPL=./order_buggy.ts|./order_fixed.ts node --test order.test.ts
// Machine 08 gives refund no guard; machine 09 (order(GUARDED)) gives it the enforced guard shipped in {false}.
import { test } from "node:test";
import fc from "fast-check";
import type { Order } from "./order_buggy.ts";

const { Order: Impl } = (await import(process.env.IMPL!)) as typeof import("./order_buggy.ts");
const GUARDED = process.env.MACHINE === "09";

type Model = { paid: boolean; shipped: boolean };

// machine invariant ShippedPaid: forbid shipped=true and paid=false ("a shipped order is always paid")
function checkInvariant(r: Order): void {
  if (r.shipped && !r.paid) throw new Error(`ShippedPaid broken: paid=${r.paid} shipped=${r.shipped}`);
}

class Pay implements fc.Command<Model, Order> {
  check = (m: Readonly<Model>) => !m.shipped; // guard: shipped in {false}
  run(m: Model, r: Order): void {
    r.pay();
    m.paid = true; // effect: paid := true
    checkInvariant(r);
  }
  toString = () => "pay";
}

class Ship implements fc.Command<Model, Order> {
  check = (m: Readonly<Model>) => m.paid; // guard: paid in {true}
  run(m: Model, r: Order): void {
    r.ship();
    m.shipped = true; // effect: shipped := true
    checkInvariant(r);
  }
  toString = () => "ship";
}

class Refund implements fc.Command<Model, Order> {
  check = (m: Readonly<Model>) => !GUARDED || !m.shipped; // guard: none (08) or shipped in {false} (09)
  run(m: Model, r: Order): void {
    r.refund();
    m.paid = false; // effect: paid := false
    checkInvariant(r);
  }
  toString = () => "refund";
}

// guard_enforced: when the guard fails, the call must throw and leave the state alone
class RefundRejected implements fc.Command<Model, Order> {
  check = (m: Readonly<Model>) => GUARDED && m.shipped;
  run(m: Model, r: Order): void {
    let threw = false;
    try {
      r.refund();
    } catch {
      threw = true;
    }
    if (!threw) throw new Error("refund() ran although its guard shipped in {false} fails");
    if (r.paid !== m.paid || r.shipped !== m.shipped) throw new Error("rejected refund changed the state");
  }
  toString = () => "refund(rejected)";
}

test("no sequence of pay/ship/refund breaks ShippedPaid", () => {
  const commands = [fc.constant(new Pay()), fc.constant(new Ship()), fc.constant(new Refund()), fc.constant(new RefundRejected())];
  fc.assert(
    fc.property(fc.commands(commands, { maxCommands: 10 }), (cmds) => {
      fc.modelRun(() => ({ model: { paid: false, shipped: false }, real: new Impl() }), cmds);
    }),
    { seed: 42 },
  );
});
