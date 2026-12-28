// The shrunk Bombadil trace (shrunk-trace.out, 5 actions) rewritten as a scripted regression test.
import { expect, test } from "@playwright/test";

test("three + presses then Escape in the label field throw nothing", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/");
  for (let i = 0; i < 3; i++) await page.getByRole("button", { name: "+" }).click();
  await page.getByLabel("Label").click();
  await page.keyboard.press("Escape");
  expect(errors).toEqual([]);
  await expect(page.locator("#count")).toHaveText("0");
});
