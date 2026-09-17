import { SignJWT } from "jose";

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
