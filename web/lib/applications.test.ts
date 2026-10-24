import { describe, expect, it, vi } from "vitest";

import { createApiClient } from "./api/client";
import {
  type Application,
  dueFollowUps,
  formatDate,
  lateness,
  listApplications,
  localToday,
  readApplicationForm,
} from "./applications";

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

function form(fields: Record<string, string>) {
  const data = new FormData();
  for (const [name, value] of Object.entries(fields)) {
    data.set(name, value);
  }
  return data;
}

describe("readApplicationForm", () => {
  const filled = {
    company: "Acme",
    role: "Engineer",
    status: "applied",
    job_url: " https://acme.test/jobs/1 ",
    follow_up_on: "2026-10-03",
    job_description: "Build things.",
    notes: "Referred by Sam.",
  };

  it("turns a filled form into the request body", () => {
    const { errors, body } = readApplicationForm(form(filled));

    expect(errors).toEqual({});
    expect(body).toEqual({ ...filled, job_url: "https://acme.test/jobs/1" });
  });

  it("sends blank optional fields as null, so an edit clears them", () => {
    const { body } = readApplicationForm(
      form({
        ...filled,
        job_url: "",
        follow_up_on: "",
        job_description: "  ",
        notes: "\n",
      }),
    );

    expect(body).toMatchObject({
      job_url: null,
      follow_up_on: null,
      job_description: null,
      notes: null,
    });
  });

  it("asks for the company and role, and an http link", () => {
    const { values, errors } = readApplicationForm(
      form({ ...filled, company: " ", role: "", job_url: "acme.test/jobs" }),
    );

    expect(errors).toEqual({
      company: "Enter the company.",
      role: "Enter the role.",
      job_url: "Enter a link that starts with http:// or https://.",
    });
    // What was typed comes back, so the form can show it again.
    expect(values.job_url).toBe("acme.test/jobs");
  });

  it("keeps line breaks as typed, not as the browser sends them", () => {
    const { body } = readApplicationForm(
      form({ ...filled, notes: "one\r\ntwo\rthree" }),
    );

    expect(body.notes).toBe("one\ntwo\nthree");
  });

  it("accepts an http link in any case", () => {
    const { errors } = readApplicationForm(
      form({ ...filled, job_url: "HTTPS://acme.test" }),
    );

    expect(errors).toEqual({});
  });
});

describe("localToday", () => {
  it("writes the local date with zero padding", () => {
    expect(localToday(new Date(2026, 9, 4, 23, 59))).toBe("2026-10-04");
    expect(localToday(new Date(2026, 0, 31, 0, 1))).toBe("2026-01-31");
  });
});

describe("dueFollowUps", () => {
  const due = (n: number, follow_up_on: string | null, status = "applied") =>
    ({
      ...application(n),
      follow_up_on,
      status,
    }) as Application;

  it("keeps follow-ups due today or earlier, oldest first", () => {
    const applications = [
      due(1, "2026-10-24"),
      due(2, "2026-10-25"),
      due(3, "2026-10-20"),
      due(4, null),
    ];
    expect(dueFollowUps(applications, "2026-10-24").map((a) => a.id)).toEqual([
      "id-3",
      "id-1",
    ]);
  });

  it("leaves out rejected applications", () => {
    const applications = [
      due(1, "2026-10-24", "rejected"),
      due(2, "2026-10-24", "offer"),
    ];
    expect(dueFollowUps(applications, "2026-10-24").map((a) => a.id)).toEqual([
      "id-2",
    ]);
  });
});

describe("lateness", () => {
  it("counts the days since the follow-up date", () => {
    expect(lateness("2026-10-24", "2026-10-24")).toBe("Today");
    expect(lateness("2026-10-23", "2026-10-24")).toBe("1 day late");
    // Across the end of daylight saving time.
    expect(lateness("2026-10-30", "2026-11-03")).toBe("4 days late");
  });
});
