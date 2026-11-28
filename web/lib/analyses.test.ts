import { describe, expect, it, vi } from "vitest";

import {
  type Analysis,
  analysisSource,
  getAnalysis,
  isPending,
  isStuck,
  startAnalysis,
} from "./analyses";
import { createApiClient } from "./api/client";

function api(status: number, body: unknown) {
  const fetch = vi.fn<(request: Request) => Promise<Response>>(async () =>
    Response.json(body, { status }),
  );
  return {
    fetch,
    client: createApiClient("token", { baseUrl: "http://api.test", fetch }),
  };
}

const analysis: Analysis = {
  id: "f1",
  application_id: "a1",
  company: "Acme",
  role: "Engineer",
  resume_id: "r1",
  status: "done",
  score: 72,
  matched_skills: [{ skill: "Python", evidence: "Built Python services" }],
  missing_skills: ["Terraform"],
  suggested_bullets: ["One", "Two", "Three"],
  model: "llama3.2:3b",
  latency_ms: 31000,
  error: null,
  created_at: "2026-10-11T18:04:01Z",
};

describe("startAnalysis", () => {
  it("returns the new analysis's id", async () => {
    const { client, fetch } = api(202, {
      analysis_id: "f1",
      status: "queued",
    });

    expect(await startAnalysis(client, "a1")).toEqual({ ok: true, id: "f1" });
    const request = fetch.mock.calls[0][0];
    expect(request.method).toBe("POST");
    expect(request.url).toBe("http://api.test/api/v1/applications/a1/analyze");
  });

  it("returns the API's message when it refuses", async () => {
    const limited = {
      error: { code: "rate_limited", message: "You've used all 10" },
    };

    expect(await startAnalysis(api(429, limited).client, "a1")).toEqual({
      ok: false,
      message: "You've used all 10",
    });
  });
});

describe("getAnalysis", () => {
  it("returns the analysis", async () => {
    expect(await getAnalysis(api(200, analysis).client, "f1")).toEqual(
      analysis,
    );
  });

  it.each([404, 422])("returns null on %i", async (status) => {
    const missing = { error: { code: "not_found", message: "Not found" } };

    expect(await getAnalysis(api(status, missing).client, "f1")).toBeNull();
  });

  it("throws other errors", async () => {
    const failed = { error: { code: "internal_error", message: "Boom" } };

    await expect(getAnalysis(api(500, failed).client, "f1")).rejects.toThrow(
      "Boom",
    );
  });

  it("throws when a proxy answers without the API's error", async () => {
    const client = createApiClient("token", {
      baseUrl: "http://api.test",
      fetch: async () => new Response(null, { status: 502 }),
    });

    await expect(getAnalysis(client, "f1")).rejects.toThrow(
      "The API couldn't answer. Try again.",
    );
  });
});

describe("isPending", () => {
  it.each([
    ["queued", true],
    ["running", true],
    ["done", false],
    ["failed", false],
  ] as const)("is %s → %s", (status, pending) => {
    expect(isPending({ ...analysis, status })).toBe(pending);
  });
});

describe("analysisSource", () => {
  it("names the model and the time it took", () => {
    expect(analysisSource({ ...analysis, latency_ms: 93_400 })).toBe(
      "Scored by llama3.2:3b in\u00a093\u00a0s.",
    );
  });

  it("says a copied result was reused", () => {
    expect(analysisSource({ ...analysis, latency_ms: 0 })).toBe(
      "Reused from an earlier analysis of this resume and job description.",
    );
  });

  it("says a seeded result is an example", () => {
    expect(
      analysisSource({ ...analysis, model: "demo data", latency_ms: 0 }),
    ).toBe("An example result that comes with the demo data.");
  });
});

describe("isStuck", () => {
  const queued: Analysis = { ...analysis, status: "queued" };
  const created = Date.parse(analysis.created_at);
  const minutes = (n: number) => created + n * 60_000;

  it("is a pending analysis older than half an hour", () => {
    expect(isStuck(queued, minutes(29))).toBe(false);
    expect(isStuck(queued, minutes(31))).toBe(true);
  });

  it("is never a finished analysis", () => {
    expect(isStuck(analysis, minutes(60))).toBe(false);
  });
});
