import assert from "node:assert/strict";

/** In-memory ledger of integer-cent balances. A balance never goes negative. */
export class Ledger {
  private readonly balances = new Map<string, number>();

  constructor(initial: Record<string, number> = {}) {
    for (const [id, cents] of Object.entries(initial)) this.balances.set(id, cents);
  }

  balance(id: string): number {
    return this.balances.get(id) ?? 0;
  }

  /** Move `cents` from one account to another; throws if `from` cannot cover it. */
  transfer(from: string, to: string, cents: number): void {
    assert.ok(Number.isInteger(cents) && cents > 0, "amount must be a positive integer");
    const have = this.balance(from);
    assert.ok(have >= cents, `insufficient funds in ${from}`);
    this.balances.set(from, have - cents);
    this.balances.set(to, this.balance(to) + cents);
  }
}
