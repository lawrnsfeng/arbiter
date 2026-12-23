import assert from "node:assert/strict";
import { test } from "node:test";

import { parseSignup, renderSignup } from "../src/signup.ts";

test("the form posts email and password", () => {
  const html = renderSignup();
  assert.match(html, /action="\/signup"/);
  assert.match(html, /name="email"/);
  assert.match(html, /name="password"/);
});

test("an error is escaped", () => {
  assert.match(renderSignup("<b>taken</b>"), /&lt;b&gt;taken&lt;\/b&gt;/);
});

test("parse normalises the email", () => {
  const s = parseSignup(new URLSearchParams("email=%20A@B.io&password=x&newsletter=yes"));
  assert.deepEqual(s, { email: "a@b.io", password: "x", newsletter: true });
});
