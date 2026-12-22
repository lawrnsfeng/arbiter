import type { Gateway } from "./gateway.ts";
import type { Order } from "./orders.ts";

export class PaymentDeclined extends Error {}

/** Capture `cents` against `ref`; throws PaymentDeclined when the gateway refuses. */
export function capture(ref: string, cents: number, gateway: Gateway): void {
  if (cents <= 0) throw new RangeError(`nothing to capture for ${ref}`);
  if (!gateway.capture(ref, cents)) throw new PaymentDeclined(ref);
}

export function receiptLine(order: Order): string {
  const state = order.paid ? "paid" : "due";
  return `${order.id}: ${(order.totalCents / 100).toFixed(2)} (${state})`;
}
