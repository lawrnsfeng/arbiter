export interface Line {
  name: string;
  qty: number;
  unitCents: number;
}

function money(cents: number): string {
  return (cents / 100).toFixed(2);
}

/** Plain-text receipt: one row per line, then the total, in `currency`. */
export function formatReceipt(lines: Line[], currency: string): string {
  const rows = lines.map((l) => `${l.qty} x ${l.name.padEnd(12)} ${money(l.qty * l.unitCents).padStart(8)}`);
  const total = lines.reduce((sum, l) => sum + l.qty * l.unitCents, 0);
  rows.push(`Total: ${money(total)} ${currency}`);
  return rows.join("\n");
}
