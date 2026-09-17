import { decodeProtectedHeader, jwtVerify } from "jose";
import { describe, expect, it } from "vitest";

import { API_TOKEN_TTL_SECONDS, mintApiToken } from "./api-token";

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
