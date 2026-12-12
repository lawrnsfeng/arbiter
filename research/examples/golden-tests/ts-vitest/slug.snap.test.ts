import { expect, test } from "vitest";
import { slug } from "./slug";

test("slugs of sample titles", () => {
  expect(["Hello, World!", "  Árbol 2026 ", "a--b"].map(slug)).toMatchSnapshot();
});
