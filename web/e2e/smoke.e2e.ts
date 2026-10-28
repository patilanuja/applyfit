import { expect, test } from "@playwright/test";

// The guest account is shared and anyone can change it, so this checks that
// the pages work, not what's on them.
test("a guest can sign in and open the board and stats", async ({ page }) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", {
      name: "Know how well you fit before you apply",
    }),
  ).toBeVisible();

  await page.goto("/signin");
  await page.getByRole("button", { name: "Try as guest" }).click();
  await expect(page.getByRole("link", { name: "Sign out" })).toBeVisible();

  await page.getByRole("link", { name: "Board", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Applications", level: 1 }),
  ).toBeVisible();
  for (const column of ["Saved", "Applied", "Interview", "Offer", "Rejected"]) {
    await expect(page.getByRole("heading", { name: column })).toBeVisible();
  }
  await expect(page.getByText(/^\d+ applications?$/)).toBeVisible();

  await page.getByRole("link", { name: "Stats", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Stats", level: 1 }),
  ).toBeVisible();
  await expect(page.getByText("Response rate", { exact: true })).toBeVisible();
  await expect(page.getByLabel(/^Week of /)).toHaveCount(8);
});
