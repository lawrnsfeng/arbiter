import { test } from "node:test";
import assert from "node:assert/strict";
import { VERSION } from "../src/version.ts";

test("version", () => {
  assert.equal(VERSION, "1.0.0");
});
