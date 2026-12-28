/** Cents as a dollar string: 1250 -> "$12.50". */
export function money(cents) {
  return `$${(cents / 100).toFixed(2)}`;
}

/** Line total in cents for a whole quantity of at least 1. */
export function lineTotal(unitCents, qty) {
  return unitCents * qty;
}
