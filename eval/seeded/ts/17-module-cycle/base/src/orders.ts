export class Order {
  readonly id: string;
  readonly totalCents: number;
  paid = false;
  readonly skus: string[] = [];

  constructor(id: string, totalCents: number) {
    this.id = id;
    this.totalCents = totalCents;
  }
}
