import { expect, test } from "vitest";
import { slug } from "./slug";

// Written from the contract comment, not from a recorded run.
test("a slug never ends with a hyphen", () => {
  expect(slug("Hello, World!")).toBe("hello-world");
});
