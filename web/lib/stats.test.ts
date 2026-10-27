import { describe, expect, it } from "vitest";

import { createApiClient } from "./api/client";
import { applications, formatRate, formatScore, getStats } from "./stats";

describe("getStats", () => {
  it("throws the API's message", async () => {
    const api = createApiClient("token", {
      baseUrl: "http://api.test",
      fetch: async () =>
        Response.json(
          { error: { code: "unauthorized", message: "Invalid token" } },
          { status: 401 },
        ),
    });
    await expect(getStats(api)).rejects.toThrow("Invalid token");
  });
});

describe("formatting", () => {
  it("rounds the rate and the score", () => {
    expect(formatRate(4 / 7)).toBe("57%");
    expect(formatRate(null)).toBe("–");
    expect(formatScore(72.67)).toBe("73");
    expect(formatScore(null)).toBe("–");
  });

  it("counts applications", () => {
    expect(applications(1)).toBe("1 application");
    expect(applications(0)).toBe("0 applications");
  });
});
