// Properties of bookingsBetween(), read off its doc comment. IMPL=./report_buggy.ts|./report_fixed.ts node --test
import { test } from "node:test";
import fc from "fast-check";
import type { Booking } from "./report_buggy.ts";

const { bookingsBetween } = (await import(process.env.IMPL!)) as typeof import("./report_buggy.ts");

// ISO days in a small range, so generated bookings often land on `from` or `to`
const day = fc
  .integer({ min: 0, max: 60 })
  .map((n) => new Date(Date.UTC(2026, 0, 1 + n)).toISOString().slice(0, 10));
const booking = fc.record({ id: fc.uuid(), day, guests: fc.integer({ min: 1, max: 9 }) });

test("a booking is kept exactly when from <= day <= to (both days included)", () => {
  fc.assert(
    fc.property(fc.array(booking), day, day, (bs: Booking[], a, b) => {
      const [from, to] = a <= b ? [a, b] : [b, a];
      const kept = bookingsBetween(bs, from, to);
      const expected = bs.filter((x) => from <= x.day && x.day <= to); // oracle: the doc comment
      if (JSON.stringify(kept) !== JSON.stringify(expected)) {
        throw new Error(`kept ${kept.map((x) => x.day)} expected ${expected.map((x) => x.day)}`);
      }
    }),
    { seed: 42 },
  );
});

test("metamorphic: widening the period never drops a booking", () => {
  fc.assert(
    fc.property(fc.array(booking), day, day, (bs: Booking[], a, b) => {
      const [from, to] = a <= b ? [a, b] : [b, a];
      const narrow = new Set(bookingsBetween(bs, from, to));
      const wide = new Set(bookingsBetween(bs, from, "2026-12-31"));
      for (const x of narrow) if (!wide.has(x)) throw new Error(`widening dropped ${x.day}`);
    }),
    { seed: 42 },
  );
});
