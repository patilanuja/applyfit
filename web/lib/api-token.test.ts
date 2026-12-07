import { decodeProtectedHeader, jwtVerify } from "jose";
import { describe, expect, it, vi } from "vitest";

import {
  API_TOKEN_TTL_SECONDS,
  fetchGuestToken,
  mintApiToken,
} from "./api-token";

const secret = "test-secret-that-is-at-least-32-bytes-long";
const key = new TextEncoder().encode(secret);

describe("mintApiToken", () => {
  it("signs an HS256 token the API can verify", async () => {
    const token = await mintApiToken(
      { sub: "github:42", name: "Ada", email: "ada@example.com" },
      secret,
    );

    expect(decodeProtectedHeader(token).alg).toBe("HS256");
    const { payload } = await jwtVerify(token, key, {
      audience: "applyfit-api",
      issuer: "applyfit-web",
    });
    expect(payload).toMatchObject({
      sub: "github:42",
      name: "Ada",
      email: "ada@example.com",
    });
  });

  it("expires after the TTL", async () => {
    const now = 1_757_000_000;
    const token = await mintApiToken({ sub: "github:42" }, secret, now);
    const { payload } = await jwtVerify(token, key, {
      currentDate: new Date(now * 1000),
    });
    expect(payload.iat).toBe(now);
    expect(payload.exp).toBe(now + API_TOKEN_TTL_SECONDS);
  });

  it("is rejected with a different secret", async () => {
    const token = await mintApiToken({ sub: "github:42" }, secret);
    const otherKey = new TextEncoder().encode(
      "another-secret-at-least-32-bytes-long",
    );
    await expect(jwtVerify(token, otherKey)).rejects.toThrow();
  });
});

describe("fetchGuestToken", () => {
  it("posts to the guest endpoint and returns the token", async () => {
    const fetch = vi.fn<(request: Request) => Promise<Response>>(async () =>
      Response.json({ token: "guest-token" }),
    );

    await expect(
      fetchGuestToken({ baseUrl: "http://api.test", fetch }),
    ).resolves.toBe("guest-token");
    const [request] = fetch.mock.calls[0];
    expect(request.url).toBe("http://api.test/api/v1/auth/guest");
    expect(request.method).toBe("POST");
  });

  it("throws when the API refuses", async () => {
    const fetch = async () => new Response(null, { status: 503 });

    await expect(
      fetchGuestToken({ baseUrl: "http://api.test", fetch }),
    ).rejects.toThrow("503");
  });
});
