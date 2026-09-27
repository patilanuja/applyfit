import { describe, expect, it, vi } from "vitest";

import { createApiClient } from "./api/client";
import { type Application, formatDate, listApplications } from "./applications";

function application(n: number): Application {
  return {
    id: `id-${n}`,
    company: `Company ${n}`,
    role: "Engineer",
    job_url: null,
    job_description: null,
    status: "saved",
    follow_up_on: null,
    notes: null,
    created_at: "2026-09-27T12:00:00Z",
    updated_at: "2026-09-27T12:00:00Z",
  };
}

/** An API that holds `total` applications and pages them like the real one. */
function fakeApi(total: number) {
  const all = Array.from({ length: total }, (_, n) => application(n));
  const fetch = vi.fn<(request: Request) => Promise<Response>>(
    async (request) => {
      const query = new URL(request.url).searchParams;
      const limit = Number(query.get("limit"));
      const offset = Number(query.get("offset"));
      const page = {
        items: all.slice(offset, offset + limit),
        total,
        limit,
        offset,
      };
      return Response.json(page);
    },
  );
  return {
    fetch,
    api: createApiClient("token", { baseUrl: "http://api.test", fetch }),
  };
}

describe("listApplications", () => {
  it("returns an empty list when there are none", async () => {
    const { api, fetch } = fakeApi(0);

    expect(await listApplications(api)).toEqual([]);
    expect(fetch).toHaveBeenCalledTimes(1);
  });

  it("follows pages until it has them all", async () => {
    const { api, fetch } = fakeApi(250);

    const applications = await listApplications(api);

    expect(applications.map((a) => a.id)).toEqual(
      Array.from({ length: 250 }, (_, n) => `id-${n}`),
    );
    const offsets = fetch.mock.calls.map(([request]) =>
      new URL(request.url).searchParams.get("offset"),
    );
    expect(offsets).toEqual(["0", "100", "200"]);
  });

  it("throws the API's error message", async () => {
    const api = createApiClient("token", {
      baseUrl: "http://api.test",
      fetch: async () =>
        Response.json(
          { error: { code: "unauthorized", message: "Token has expired" } },
          { status: 401 },
        ),
    });

    await expect(listApplications(api)).rejects.toThrow("Token has expired");
  });
});

describe("formatDate", () => {
  it("prints the calendar day in any time zone", () => {
    expect(formatDate("2026-10-03")).toBe("Oct 3");
    expect(formatDate("2026-01-01")).toBe("Jan 1");
  });
});
