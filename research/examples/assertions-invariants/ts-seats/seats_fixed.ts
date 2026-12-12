// Seat booking. Contract (README of the shop): a show is never oversold.
import assert from "node:assert/strict";

export interface Payments {
  charge(): Promise<void>;
}

export class Seats {
  left: number;
  pay: Payments;

  constructor(capacity: number, pay: Payments) {
    this.left = capacity;
    this.pay = pay;
  }

  async book(): Promise<void> {
    if (this.left === 0) throw new Error("sold out");
    this.left -= 1; // reserve before the suspension point
    try {
      await this.pay.charge();
    } catch (e) {
      this.left += 1; // give the seat back when payment fails
      throw e;
    }
    assert.ok(this.left >= 0, "NeverOversold: left >= 0");
  }
}
