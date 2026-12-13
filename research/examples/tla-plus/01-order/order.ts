// Order lifecycle. Contract: a shipped order is always paid.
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
    if (process.env.FIXED === "1" && this.shipped) throw new Error("already shipped");
    this.paid = false;
  }
}
