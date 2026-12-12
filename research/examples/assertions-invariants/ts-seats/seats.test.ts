import { test } from "node:test";
import assert from "node:assert/strict";

const { Seats } = await import(process.env.SEATS ?? "./seats.ts");

const pay = { charge: () => new Promise<void>((r) => setTimeout(r, 5)) };

test("two concurrent bookings for the last seat: one wins, one is sold out", async () => {
  const s = new Seats(1, pay);
  const results = await Promise.allSettled([s.book(), s.book()]);
  const reasons = results.map((r) => (r.status === "rejected" ? String(r.reason.message) : "ok"));
  assert.deepEqual(reasons.sort(), ["ok", "sold out"]);
  assert.equal(s.left, 0);
});

test("a single booking succeeds", async () => {
  const s = new Seats(1, pay);
  await s.book();
  assert.equal(s.left, 0);
});
