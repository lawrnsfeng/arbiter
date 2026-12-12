// Order lifecycle. Contract: a shipped order is always paid. (TS twin of seeded case 09: refund() is guarded.)
export class Order {
  paid = false;
  shipped = false;

  pay(): void {
    if (this.shipped) throw new Error("already shipped");
    this.paid = true;
  }

  ship(): void {
    if (!this.paid) throw new Error("unpaid");
    this.shipped = true;
  }

  refund(): void {
    if (this.shipped) throw new Error("already shipped");
    this.paid = false;
  }
}
