import { defineConfig, devices } from "@playwright/test";

// Runs against the app the Tests workflow starts in CI, a deployed site
// (BASE_URL), or `make dev` locally. Tests tagged @writes add data, so
// `pnpm e2e:live` leaves them out for shared sites.
export default defineConfig({
  testDir: "e2e",
  // Named *.e2e.ts, so Vitest's *.test.ts and *.spec.ts patterns skip them.
  testMatch: "*.e2e.ts",
  // A sleeping API on Render takes about a minute to wake.
  timeout: 3 * 60_000,
  expect: { timeout: 90_000 },
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI
    ? [
        ["github"],
        ["list"],
        ["junit", { outputFile: "reports/e2e.xml" }],
        ["html", { open: "never" }],
      ]
    : "list",
  use: {
    baseURL: process.env.BASE_URL ?? "http://localhost:3000",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    video: "retain-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
});
