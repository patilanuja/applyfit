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

// Longer than any analysis takes, even with retries and a queue ahead of it.
const STUCK_AFTER_MS = 30 * 60 * 1000;

/** Pending for so long that something went wrong: the page stops polling. */
export function isStuck(analysis: Analysis, now: number = Date.now()): boolean {
  return (
    isPending(analysis) &&
    now - Date.parse(analysis.created_at) > STUCK_AFTER_MS
  );
}

// The model the API's guest seed (api/app/services/guest_seed.py) names.
const DEMO_MODEL = "demo data";

/** How the result was made: by which model, or copied from an earlier run. */
export function analysisSource(analysis: Analysis): string {
  // Checked first: demo results also have no time spent on them.
  if (analysis.model === DEMO_MODEL) {
    return "An example result that comes with the demo data.";
  }
  // The API copies a cached result with no time spent on it.
  if (analysis.latency_ms === 0) {
    return "Reused from an earlier analysis of this resume and job description.";
  }
  const seconds = Math.round((analysis.latency_ms ?? 0) / 1000);
  // Non-breaking spaces keep "in 93 s." together on one line.
  return `Scored by ${analysis.model} in\u00a0${seconds}\u00a0s.`;
}
