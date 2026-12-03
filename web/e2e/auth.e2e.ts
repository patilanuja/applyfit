import { expect, test } from "@playwright/test";

import { signInAsGuest } from "./guest";

test("signed-out visitors are sent to sign in", async ({ page }) => {
  await page.goto("/board");
  // Sent back to the board after signing in; the slash may be encoded.
  await expect(page).toHaveURL(/\/signin\?callbackUrl=(%2F|\/)board/);
  await expect(
    page.getByRole("button", { name: "Try as guest" }),
  ).toBeVisible();
});

test("a guest lands on the page that asked for sign-in", async ({ page }) => {
  await page.goto("/stats");
  await page.getByRole("button", { name: "Try as guest" }).click();

  await expect(page).toHaveURL(/\/stats$/);
});

test("a guest can sign out", async ({ page }) => {
  await signInAsGuest(page);
  await page.getByRole("link", { name: "Sign out" }).click();
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(
    page.getByRole("banner").getByRole("link", { name: "Sign in" }),
  ).toBeVisible();

  await page.goto("/board");
  await expect(page).toHaveURL(/\/signin/);
});
