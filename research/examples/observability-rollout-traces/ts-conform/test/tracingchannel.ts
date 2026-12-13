// The same recorder with no dependency: Node's built-in diagnostics_channel.tracingChannel instead of OpenTelemetry.
import { tracingChannel } from "node:diagnostics_channel";
import { Order } from "../src/order.ts";

const steps: object[] = [];
const state = (o: Order) => ({ paid: String(o.paid), shipped: String(o.shipped) });
for (const name of ["pay", "ship", "refund"] as const) {
  const ch = tracingChannel(`order.${name}`);
  ch.subscribe({
    start: (m: any) => { if (!steps.length) steps.push({ state: state(m.self) }); },
    end: (m: any) => steps.push({ ...(m.error ? {} : { action: name }), state: state(m.self) }),
    asyncStart() {}, asyncEnd() {}, error() {},
  });
  const orig = Order.prototype[name];
  Order.prototype[name] = function (this: Order) { return ch.traceSync(orig, { self: this }, this); };
}
const o = new Order();
o.pay(); o.ship(); o.refund();
console.log(JSON.stringify(steps));
