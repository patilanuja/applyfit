import { SignJWT } from "jose";
import type { ClientOptions } from "openapi-fetch";

import { createApiClient } from "./api/client";

// Short-lived: the Auth.js session callback mints a new one before it expires.
export const API_TOKEN_TTL_SECONDS = 15 * 60;

export type ApiTokenClaims = {
  sub: string;
  name?: string | null;
  email?: string | null;
  picture?: string | null;
};

/** Signs the HS256 token FastAPI verifies, with the AUTH_SECRET both sides share. */
export async function mintApiToken(
  { sub, ...profile }: ApiTokenClaims,
  secret: string,
  now: number = Math.floor(Date.now() / 1000),
): Promise<string> {
  return new SignJWT(profile)
    .setProtectedHeader({ alg: "HS256" })
    .setSubject(sub)
    .setIssuer("applyfit-web")
    .setAudience("applyfit-api")
    .setIssuedAt(now)
    .setExpirationTime(now + API_TOKEN_TTL_SECONDS)
    .sign(new TextEncoder().encode(secret));
}

/** Asks the API for a token for the shared guest account. */
export async function fetchGuestToken(
  options?: Pick<ClientOptions, "baseUrl" | "fetch">,
): Promise<string> {
  const { data, response } = await createApiClient(undefined, options).POST(
    "/api/v1/auth/guest",
    { cache: "no-store" },
  );
  if (!data) {
    throw new Error(`Guest login failed with HTTP ${response.status}`);
  }
  return data.token;
}
