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

/** The dialog's form fields, named as the API names them. */
export const FORM_FIELDS = [
  "company",
  "role",
  "status",
  "job_url",
  "follow_up_on",
  "job_description",
  "notes",
] as const;
export type FormField = (typeof FORM_FIELDS)[number];
export type FormValues = Record<FormField, string>;
export type FormErrors = Partial<Record<FormField, string>>;

const optional = (value: string) => value.trim() || null;

/**
 * Reads the dialog's form into the API's request body. Checks up front what
 * the API would reject with a message that's harder to act on.
 */
export function readApplicationForm(formData: FormData) {
  // Browsers send textarea line breaks as CRLF; keep them as typed.
  const values = Object.fromEntries(
    FORM_FIELDS.map((field) => [
      field,
      String(formData.get(field) ?? "").replace(/\r\n?/g, "\n"),
    ]),
  ) as FormValues;

  const errors: FormErrors = {};
  if (!values.company.trim()) {
    errors.company = "Enter the company.";
  }
  if (!values.role.trim()) {
    errors.role = "Enter the role.";
  }
  const jobUrl = optional(values.job_url);
  if (jobUrl && !/^https?:\/\/[^\s/]+/i.test(jobUrl)) {
    errors.job_url = "Enter a link that starts with http:// or https://.";
  }

  const body: components["schemas"]["ApplicationCreate"] = {
    company: values.company,
    role: values.role,
    status: values.status as ApplicationStatus,
    job_url: jobUrl,
    follow_up_on: optional(values.follow_up_on),
    job_description: optional(values.job_description),
    notes: optional(values.notes),
  };
  return { values, errors, body };
}
