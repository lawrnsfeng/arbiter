import assert from "node:assert/strict";
import { test } from "node:test";

import { Cart, MAX_PER_SKU } from "../src/cart/cart.ts";
import { cartAfterLogin } from "../src/checkout/login.ts";

test("add caps each line", () => {
  const c = new Cart();
  c.add("tea", MAX_PER_SKU);
  c.add("tea", 3);
  assert.equal(c.count(), MAX_PER_SKU);
});

test("add rejects a non-positive quantity", () => {
  assert.throws(() => new Cart().add("tea", 0), RangeError);
});

test("login keeps the user's cart when the guest cart is empty", () => {
  const user = new Cart();
  user.add("tea", 1);
  assert.equal(cartAfterLogin(new Cart(), user), user);
});
