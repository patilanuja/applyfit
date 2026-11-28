import { describe, expect, it, vi } from "vitest";

import { createApiClient } from "./api/client";
import { getActiveResume, sendResume } from "./resumes";

function api(status: number, body: unknown) {
  const fetch = vi.fn<(request: Request) => Promise<Response>>(async () =>
    Response.json(body, { status }),
  );
  return {
    fetch,
    client: createApiClient("token", { baseUrl: "http://api.test", fetch }),
  };
}

const resume = {
  id: "r1",
  filename: "cv.pdf",
  raw_text: "Ada Lovelace",
  created_at: "2026-10-02T20:01:04Z",
};

describe("getActiveResume", () => {
  it("returns the active resume", async () => {
    expect(await getActiveResume(api(200, resume).client)).toEqual(resume);
  });

  it("returns null before the first upload", async () => {
    const notFound = { error: { code: "not_found", message: "No resume" } };

    expect(await getActiveResume(api(404, notFound).client)).toBeNull();
  });

  it("throws other errors", async () => {
    const failed = { error: { code: "internal_error", message: "Boom" } };

    await expect(getActiveResume(api(500, failed).client)).rejects.toThrow(
      "Boom",
    );
  });

  it("throws when a proxy answers without the API's error", async () => {
    const client = createApiClient("token", {
      baseUrl: "http://api.test",
      fetch: async () => new Response(null, { status: 502 }),
    });

    await expect(getActiveResume(client)).rejects.toThrow(
      "The API couldn't answer. Try again.",
    );
  });
});

describe("sendResume", () => {
  it("sends the file as multipart form data", async () => {
    const { client, fetch } = api(201, resume);
    const file = new File(["%PDF-1.4"], "cv.pdf", { type: "application/pdf" });

    expect(await sendResume(client, file)).toBeNull();

    const request = fetch.mock.calls[0][0];
    expect(request.headers.get("Content-Type")).toMatch(
      /^multipart\/form-data; boundary=/,
    );
    const sent = (await request.formData()).get("file");
    expect(sent).toBeInstanceOf(File);
    expect(await (sent as File).text()).toBe("%PDF-1.4");
  });

  it("returns the API's message when it refuses the file", async () => {
    const refused = {
      error: {
        code: "unsupported_media_type",
        message: "The file must be a PDF",
      },
    };
    const file = new File(["PK"], "cv.zip");

    expect(await sendResume(api(415, refused).client, file)).toBe(
      "The file must be a PDF",
    );
  });

  it("fails when a proxy answers without the API's error", async () => {
    const file = new File(["%PDF-1.4"], "cv.pdf", { type: "application/pdf" });
    const empty = createApiClient("token", {
      baseUrl: "http://api.test",
      fetch: async () => new Response(null, { status: 502 }),
    });
    const html = createApiClient("token", {
      baseUrl: "http://api.test",
      fetch: async () =>
        new Response("<h1>Bad gateway</h1>", {
          status: 502,
          headers: { "Content-Type": "text/html" },
        }),
    });

    for (const client of [empty, html]) {
      expect(await sendResume(client, file)).toBe(
        "The API couldn't answer. Try again.",
      );
    }
  });
});
