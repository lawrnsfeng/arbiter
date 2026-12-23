import assert from "node:assert/strict";
import { test } from "node:test";

import { BatchWriter } from "../src/writer.ts";

test("a full batch goes to the sink", () => {
  const got: string[][] = [];
  const w = new BatchWriter((b) => got.push(b), 2);
  w.write("a");
  w.write("b");
  w.write("c");
  assert.deepEqual(got, [["a", "b"]]);
});

test("close flushes the rest", () => {
  const got: string[][] = [];
  const w = new BatchWriter((b) => got.push(b), 10);
  w.write("a");
  w.close();
  assert.deepEqual(got, [["a"]]);
});
