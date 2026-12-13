// The state gate's counterexample (a_check, b_check, a_commit1, b_commit0; ../model/01-enumerate.out) as one
// fixed schedule. fc.schedulerFor([...]) releases scheduled tasks in the given order, so the test is deterministic.
// Usage: node --test trace.test.ts            (Seats: fails)
//        IMPL=SeatsFixed node --test trace.test.ts  (passes)
import { test } from "node:test";
import assert from "node:assert/strict";
import fc from "fast-check";
import { Seats, SeatsFixed } from "./seats.ts";

const Impl = process.env.IMPL === "SeatsFixed" ? SeatsFixed : Seats;

test(`${Impl.name}: a seat is never sold twice under a_check, b_check, a_commit1, b_commit0`, async () => {
  // Scheduled tasks in creation order: 1 = a arrives, 2 = b arrives, then each charge as book() awaits it.
  const s = fc.schedulerFor([1, 2, 3, 4]);
  const seats = new Impl({ charge: s.scheduleFunction(async () => {}) });
  const outcomes: string[] = [];
  const call = (who: string) =>
    s
      .schedule(Promise.resolve(`${who} arrives`))
      .then(() => seats.book())
      .then(
        () => outcomes.push(`${who} booked`),
        (e: Error) => outcomes.push(`${who} ${e.message}`),
      );
  await s.waitFor(Promise.all([call("a"), call("b")]));
  assert.ok(seats.left >= 0, `left=${seats.left}, outcomes=${outcomes.join(", ")}`);
});
