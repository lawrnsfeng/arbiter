export const MAX_PER_SKU = 10;

export class Cart {
  items = new Map<string, number>();
  coupon: string | null = null;

  /** Add `qty` of `sku`, capped at MAX_PER_SKU per line. */
  add(sku: string, qty: number): void {
    if (!Number.isInteger(qty) || qty <= 0) throw new RangeError(`quantity must be a positive integer, got ${qty}`);
    this.items.set(sku, Math.min((this.items.get(sku) ?? 0) + qty, MAX_PER_SKU));
  }

  count(): number {
    let n = 0;
    for (const qty of this.items.values()) n += qty;
    return n;
  }

  apply(coupon: string): void {
    this.coupon ??= coupon;
  }
}
