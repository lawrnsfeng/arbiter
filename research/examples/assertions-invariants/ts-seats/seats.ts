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
    if (this.left === 0) throw new Error("sold out"); // check
    await this.pay.charge(); // another book() can run here
    this.left -= 1; // act
    assert.ok(this.left >= 0, "NeverOversold: left >= 0"); // invariant after the effect
  }
}
