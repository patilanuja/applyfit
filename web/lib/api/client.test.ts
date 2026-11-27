import { describe, expect, it, vi } from "vitest";

import { apiError, createApiClient, errorMessage } from "./client";

function fakeFetch(status: number, body: unknown) {
  return vi.fn<(request: Request) => Promise<Response>>(
    async () =>
      new Response(JSON.stringify(body), {
        status,
        headers: { "Content-Type": "application/json" },
      }),
  );
}

describe("createApiClient", () => {
  it("sends the token and query to the API base URL", async () => {
    const page = { items: [], total: 0, limit: 10, offset: 0 };
    const fetch = fakeFetch(200, page);
    const api = createApiClient("token-123", {
      baseUrl: "http://api.test",
      fetch,
    });

    const { data } = await api.GET("/api/v1/applications", {
      params: { query: { status: "applied", limit: 10 } },
    });

    expect(data).toEqual(page);
    const request = fetch.mock.calls[0][0];
    expect(request.url).toBe(
      "http://api.test/api/v1/applications?status=applied&limit=10",
    );
    expect(request.headers.get("Authorization")).toBe("Bearer token-123");
  });

  it("returns the API's error shape on failure", async () => {
    const error = { code: "not_found", message: "Application not found" };
    const api = createApiClient("token-123", {
      baseUrl: "http://api.test",
      fetch: fakeFetch(404, { error }),
    });

    const result = await api.DELETE("/api/v1/applications/{application_id}", {
      params: { path: { application_id: "missing" } },
    });

    expect(result.response.status).toBe(404);
    expect(result.error?.error).toEqual(error);
  });

  it("sends no Authorization header without a token", async () => {
    const fetch = fakeFetch(200, { token: "guest" });
    const api = createApiClient(undefined, {
      baseUrl: "http://api.test",
      fetch,
    });

    await api.POST("/api/v1/auth/guest");

    expect(fetch.mock.calls[0][0].headers.has("Authorization")).toBe(false);
  });
});

describe("apiError", () => {
  it("reads the API's error", () => {
    const error = { code: "not_found", message: "Application not found" };

    expect(apiError({ error })).toEqual(error);
    expect(errorMessage({ error })).toBe("Application not found");
  });

  it("is null for a body that isn't the API's", () => {
    for (const body of ["<h1>Bad gateway</h1>", "", undefined, null]) {
      expect(apiError(body)).toBeNull();
      expect(errorMessage(body)).toBe("The API couldn't answer. Try again.");
    }
  });
});
