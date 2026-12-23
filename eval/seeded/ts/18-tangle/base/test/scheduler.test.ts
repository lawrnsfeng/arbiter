import assert from "node:assert/strict";
import { test } from "node:test";

import { Scheduler } from "../src/jobs/index.ts";

test("ready jobs run in order", () => {
  const s = new Scheduler();
  s.enqueue("a");
  s.enqueue("b");
  assert.deepEqual([s.next(), s.next(), s.next()], ["a", "b", undefined]);
});

test("a timer job waits for its deadline", () => {
  const s = new Scheduler();
  s.after(10, "late");
  s.tick(9);
  assert.equal(s.next(), undefined);
  s.tick(10);
  assert.equal(s.next(), "late");
});
