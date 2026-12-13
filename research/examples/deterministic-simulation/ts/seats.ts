// Check-then-act across an await: the seat count is checked, the payment is awaited, then the seat is taken.
// While `charge()` is pending, another `book()` can pass the same check.
export interface Payments {
  charge(): Promise<void>;
}

export class Seats {
  left = 1;
  pay: Payments;
  constructor(pay: Payments) {
    this.pay = pay;
  }

  async book(): Promise<void> {
    if (this.left === 0) throw new Error("sold out");
    await this.pay.charge();
    this.left -= 1;
  }
}

// Half fix: takes the seat before the await but keeps it when the charge fails, so a declined card loses a seat.
export class SeatsNoRollback {
  left = 1;
  pay: Payments;
  constructor(pay: Payments) {
    this.pay = pay;
  }

  async book(): Promise<void> {
    if (this.left === 0) throw new Error("sold out");
    this.left -= 1;
    await this.pay.charge();
  }
}

// Fix: take the seat before the await, so no other call can see it free; give it back if the charge fails.
export class SeatsFixed {
  left = 1;
  pay: Payments;
  constructor(pay: Payments) {
    this.pay = pay;
  }

  async book(): Promise<void> {
    if (this.left === 0) throw new Error("sold out");
    this.left -= 1;
    try {
      await this.pay.charge();
    } catch (e) {
      this.left += 1;
      throw e;
    }
  }
}
