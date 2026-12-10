import { expect, type Page } from "@playwright/test";

/** The board's columns, in order. */
export const STATUSES = ["Saved", "Applied", "Interview", "Offer", "Rejected"];

/** Signs in as the shared guest and opens the board. */
export async function signInAsGuest(page: Page) {
  await page.goto("/signin");
  await page.getByRole("button", { name: "Try as guest" }).click();
  await expect(page.getByRole("link", { name: "Sign out" })).toBeVisible();
  await page.getByRole("link", { name: "Board", exact: true }).click();
  await expect(page.getByText(/^\d+ applications?$/)).toBeVisible();
}

/** A board column: its heading names the status. */
export function column(page: Page, status: string) {
  return page.getByRole("region", { name: new RegExp(`^${status}\\b`) });
}

/** Adds an application through the dialog; returns the company name it used. */
export async function addApplication(page: Page) {
  // Unique per run: the guest account is shared.
  const company = `E2E Robotics ${Date.now()}`;
  await page.getByRole("button", { name: "Add application" }).click();
  const dialog = page.getByRole("dialog", { name: "Add application" });
  await dialog.getByLabel("Company").fill(company);
  await dialog.getByLabel("Role").fill("Test Automation Engineer");
  await dialog.getByRole("button", { name: "Save" }).click();
  await expect(dialog).toBeHidden();
  return company;
}
