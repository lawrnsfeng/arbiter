import assert from "node:assert/strict";
import { test } from "node:test";
import { remove, title } from "../public/list.js";

const FRUITS = [
  { id: 1, name: "Apple" },
  { id: 2, name: "Banana" },
];

test("remove drops exactly the item", () => {
  assert.deepEqual(remove(FRUITS, 1), [{ id: 2, name: "Banana" }]);
  assert.equal(remove(FRUITS, 9).length, 2);
});

test("title names the item or says it is gone", () => {
  assert.equal(title(FRUITS, 2), "Banana");
  assert.equal(title(FRUITS, 9), "Gone");
});
