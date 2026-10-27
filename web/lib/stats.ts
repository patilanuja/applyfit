import type { createApiClient } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

export type Stats = components["schemas"]["Stats"];

/** The signed-in user's stats. */
export async function getStats(
  api: ReturnType<typeof createApiClient>,
): Promise<Stats> {
  const { data, error } = await api.GET("/api/v1/stats");
  if (error) {
    throw new Error(error.error.message);
  }
  return data;
}

/** 0.5714 → "57%"; no rate yet → "–". */
export function formatRate(rate: number | null): string {
  return rate === null ? "–" : `${Math.round(rate * 100)}%`;
}

/** 72.67 → "73"; no score yet → "–". */
export function formatScore(score: number | null): string {
  return score === null ? "–" : String(Math.round(score));
}

/** "1 application" or "3 applications". */
export function applications(count: number): string {
  return count === 1 ? "1 application" : `${count} applications`;
}
