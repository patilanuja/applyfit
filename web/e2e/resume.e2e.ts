import { expect, test } from "@playwright/test";

import { signInAsGuest } from "./guest";

test("the resume page shows the text analyses read", async ({ page }) => {
  await signInAsGuest(page);
  await page.getByRole("link", { name: "Resume", exact: true }).click();

  await expect(
    page.getByRole("heading", { name: "Resume", level: 1 }),
  ).toBeVisible();
  await expect(page.getByRole("heading", { name: /\.pdf$/ })).toBeVisible();
  await expect(page.getByText(/^Uploaded .+ characters$/)).toBeVisible();
});
