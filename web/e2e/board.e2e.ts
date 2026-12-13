import { expect, test } from "@playwright/test";

import { addApplication, column, signInAsGuest } from "./guest";

const STATUSES = ["Saved", "Applied", "Interview", "Offer", "Rejected"];

test.beforeEach(async ({ page }) => {
  await signInAsGuest(page);
});

test("the columns hold every application", async ({ page }) => {
  const total = Number(
    (await page.getByText(/^\d+ applications?$/).innerText()).split(" ")[0],
  );
  let cards = 0;
  for (const status of STATUSES) {
    cards += await column(page, status)
      .locator("[data-application-id]")
      .count();
  }
  expect(cards).toBe(total);
});

test("a fit score opens its analysis", async ({ page }) => {
  const card = page
    .locator("[data-application-id]")
    .filter({ hasText: /Fit \d+\/100/ })
    .first();
  const score = (await card.innerText()).match(/Fit (\d+)\/100/)![1];
  await card.click();

  // The cached result replaces the Analyze fit button.
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByRole("button", { name: "Analyze fit" })).toHaveCount(
    0,
  );
  await dialog.getByRole("link", { name: `Fit ${score}/100` }).click();

  await expect(page).toHaveURL(/\/analyses\//);
  await expect(page.getByText(`${score}/100`, { exact: true })).toBeVisible();
  for (const name of ["Missing", "Matched, with evidence"]) {
    await expect(page.getByRole("heading", { name })).toBeVisible();
  }
  await expect(
    page.getByRole("heading", { name: "Suggested resume bullets" }),
  ).toBeVisible();
});

test("a card opens to read, and Edit turns it into a form", async ({
  page,
}) => {
  const card = page.locator("[data-application-id]").first();
  const company = await card.getByRole("heading").innerText();
  await card.click();

  const view = page.getByRole("dialog", { name: company });
  await expect(view.getByText("Status")).toBeVisible();
  await expect(view.getByRole("textbox")).toHaveCount(0);
  await view.getByRole("button", { name: "Edit" }).click();

  const form = page.getByRole("dialog", { name: "Edit application" });
  await expect(form.getByLabel("Company")).toHaveValue(company);
  await expect(form.getByRole("button", { name: "Save" })).toBeVisible();
});

test("a link that can't be read says why", async ({ page }) => {
  await page.getByRole("button", { name: "Add application" }).click();
  const dialog = page.getByRole("dialog", { name: "Add application" });
  // The API only reads public pages, so this one fails without leaving it.
  await dialog.getByLabel("Job link").fill("http://localhost/jobs/42");
  await dialog.getByRole("button", { name: "Fill from link" }).click();

  await expect(
    dialog.getByText("That link doesn't lead to a public website."),
  ).toBeVisible();
  await expect(dialog.getByLabel("Company")).toHaveValue("");
});

test("saving an empty application says what's missing", async ({ page }) => {
  await page.getByRole("button", { name: "Add application" }).click();
  const dialog = page.getByRole("dialog", { name: "Add application" });
  await dialog.getByRole("button", { name: "Save" }).click();

  await expect(dialog.getByText("Enter the company.")).toBeVisible();
  await expect(dialog.getByText("Enter the role.")).toBeVisible();
});

test(
  "an added application lands in Saved",
  { tag: "@writes" },
  async ({ page }) => {
    const company = await addApplication(page);

    await expect(column(page, "Saved").getByText(company)).toBeVisible();
  },
);

test(
  "the arrow keys move a card to the next column",
  {
    tag: "@writes",
  },
  async ({ page }) => {
    const company = await addApplication(page);
    const card = page
      .locator("[data-application-id]")
      .filter({ hasText: company });

    await card.focus();
    await card.press("ArrowRight");

    await expect(column(page, "Applied").getByText(company)).toBeVisible();
    await expect(column(page, "Saved").getByText(company)).toHaveCount(0);
  },
);

test(
  "a deleted application leaves the board",
  { tag: "@writes" },
  async ({ page }) => {
    const company = await addApplication(page);
    await page.getByText(company).click();
    await page
      .getByRole("dialog", { name: company })
      .getByRole("button", { name: "Edit" })
      .click();
    const dialog = page.getByRole("dialog", { name: "Edit application" });

    await dialog.getByRole("button", { name: "Delete" }).click();
    await dialog.getByRole("button", { name: "Delete for good" }).click();

    await expect(dialog).toBeHidden();
    await expect(page.getByText(company)).toHaveCount(0);
  },
);
