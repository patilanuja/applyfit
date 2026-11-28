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

export type ApiClient = ReturnType<typeof createApiClient>;

/**
 * The API's error from a failed response, or null if the body isn't one. A
 * proxy in front of the API can answer with an HTML page or nothing at all,
 * which openapi-fetch returns as a string or undefined.
 */
export function apiError(error: unknown): ApiError | null {
  return typeof error === "object" && error !== null && "error" in error
    ? (error as { error: ApiError }).error
    : null;
}

/** What to tell the user about a failed response. */
export function errorMessage(error: unknown): string {
  return apiError(error)?.message ?? "The API couldn't answer. Try again.";
}

/**
 * The data of a successful response; otherwise throws what to tell the user.
 * Checks the status, since a failure without the API's body has no error.
 */
export function unwrap<T>({
  data,
  error,
  response,
}: {
  data?: T;
  error?: unknown;
  response: Response;
}): T {
  if (!response.ok) {
    throw new Error(errorMessage(error));
  }
  return data as T;
}
