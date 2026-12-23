import assert from "node:assert/strict";
import { test } from "node:test";

import { getNote, listNotes, putNote } from "../src/web/handlers.ts";

test("put then get", () => {
  const disk = new Map<string, string>();
  assert.equal(putNote(disk, "a", { text: "hi" }), 204);
  assert.deepEqual(getNote(disk, "a"), [200, { text: "hi" }]);
  assert.deepEqual(listNotes(disk), [200, ["a"]]);
});

test("a missing note is 404", () => {
  assert.deepEqual(getNote(new Map(), "nope"), [404, {}]);
});
