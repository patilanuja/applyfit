import { defineConfig, devices } from "@playwright/test";

// The smoke test runs against a deployed preview in CI, or `make dev` locally.
export default defineConfig({
  testDir: "e2e",
  // Named *.e2e.ts, so Vitest's *.test.ts and *.spec.ts patterns skip them.
  testMatch: "*.e2e.ts",
  // A sleeping API on Render takes about a minute to wake.
  timeout: 3 * 60_000,
  expect: { timeout: 90_000 },
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["github"], ["list"]] : "list",
  use: {
    baseURL: process.env.BASE_URL ?? "http://localhost:3000",
    trace: "retain-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
});
