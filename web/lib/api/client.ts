import createClient, { type ClientOptions } from "openapi-fetch";

import type { components, paths } from "./schema";

export type ApiError = components["schemas"]["ErrorResponse"]["error"];

/**
 * A typed client for the ApplyFit API. Pass the session's API token to call
 * signed-in routes. Types come from schema.d.ts: run `make api-client` after
 * changing the API.
 */
export function createApiClient(
  token?: string,
  // Only these, so nothing can replace the Authorization header.
  options: Pick<ClientOptions, "baseUrl" | "fetch"> = {},
) {
  return createClient<paths>({
    baseUrl: process.env.NEXT_PUBLIC_API_URL,
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    ...options,
  });
}
