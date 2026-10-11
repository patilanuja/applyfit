import type { createApiClient } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

type ApiClient = ReturnType<typeof createApiClient>;

export type Analysis = components["schemas"]["FitAnalysisOut"];

export type StartResult =
  { ok: true; id: string } | { ok: false; message: string };

/**
 * Queues a fit analysis, or gets a cached result at once. Returns the API's
 * message when it refuses, e.g. without a job description or over the limit.
 */
export async function startAnalysis(
  api: ApiClient,
  applicationId: string,
): Promise<StartResult> {
  const { data, error } = await api.POST(
    "/api/v1/applications/{application_id}/analyze",
    { params: { path: { application_id: applicationId } } },
  );
  if (error) {
    return { ok: false, message: error.error.message };
  }
  return { ok: true, id: data.analysis_id };
}

/** The analysis, or null if it doesn't exist or isn't the user's. */
export async function getAnalysis(
  api: ApiClient,
  id: string,
): Promise<Analysis | null> {
  const { data, error, response } = await api.GET(
    "/api/v1/analyses/{analysis_id}",
    { params: { path: { analysis_id: id } } },
  );
  // 422: the id isn't a UUID, so no analysis can have it.
  if (response.status === 404 || response.status === 422) {
    return null;
  }
  if (error) {
    throw new Error(error.error.message);
  }
  return data;
}

/** Still waiting for the worker: the page keeps polling. */
export function isPending(analysis: Analysis): boolean {
  return analysis.status === "queued" || analysis.status === "running";
}
