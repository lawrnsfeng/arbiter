// The scripted happy path a requirement-driven e2e suite would write for the fixture.
import { expect, test } from "@playwright/test";

test("counter counts, a detail opens and closes, delete removes a row", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "+" }).click();
  await page.getByRole("button", { name: "+" }).click();
  await expect(page.locator("#count")).toHaveText("2");

  await page.getByRole("link", { name: "Banana" }).click();
  await expect(page.locator("#detail-title")).toHaveText("Banana");
  await page.getByRole("link", { name: "Back" }).click();

  await page.getByRole("button", { name: "Delete" }).first().click();
  await expect(page.locator("#items li")).toHaveCount(2);
  await expect(page.locator("#badge")).toHaveText("2");
});
