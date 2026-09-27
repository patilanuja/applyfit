import type { createApiClient } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

export type Application = components["schemas"]["ApplicationOut"];
export type ApplicationStatus = components["schemas"]["ApplicationStatus"];

/** Board columns, in the order an application moves through them. */
export const STATUSES: { value: ApplicationStatus; label: string }[] = [
  { value: "saved", label: "Saved" },
  { value: "applied", label: "Applied" },
  { value: "interview", label: "Interview" },
  { value: "offer", label: "Offer" },
  { value: "rejected", label: "Rejected" },
];

// The largest page the API returns.
const PAGE_SIZE = 100;

/** Every application of the token's user, newest first. */
export async function listApplications(
  api: ReturnType<typeof createApiClient>,
): Promise<Application[]> {
  const applications: Application[] = [];
  while (true) {
    const { data, error } = await api.GET("/api/v1/applications", {
      params: { query: { limit: PAGE_SIZE, offset: applications.length } },
    });
    if (error) {
      throw new Error(error.error.message);
    }
    applications.push(...data.items);
    if (data.items.length === 0 || applications.length >= data.total) {
      return applications;
    }
  }
}

// A date without a time is parsed as UTC midnight, so it's shown in UTC too:
// that way the server and the browser print the same day.
const dateFormat = new Intl.DateTimeFormat("en-US", {
  month: "short",
  day: "numeric",
  timeZone: "UTC",
});

/** "2026-10-03" → "Oct 3" */
export function formatDate(value: string): string {
  return dateFormat.format(new Date(value));
}
