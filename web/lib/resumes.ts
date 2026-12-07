import { type ApiClient, errorMessage, unwrap } from "./api/client";
import type { components } from "@/lib/api/schema";

export type Resume = components["schemas"]["ResumeOut"];

// The API's limit; checked in the browser too, so a big file isn't sent at all.
export const MAX_RESUME_MB = 2;
export const MAX_RESUME_BYTES = MAX_RESUME_MB * 1024 * 1024;

/** The user's active resume, or null before the first upload. */
export async function getActiveResume(api: ApiClient): Promise<Resume | null> {
  const result = await api.GET("/api/v1/resumes/active");
  return result.response.status === 404 ? null : unwrap(result);
}

/** Uploads a PDF; returns the API's error message if it refuses it. */
export async function sendResume(
  api: ApiClient,
  file: File,
): Promise<string | null> {
  const { error, response } = await api.POST("/api/v1/resumes", {
    // The spec types a binary field as a string, so the File goes in here.
    body: { file: file.name },
    bodySerializer: () => {
      const form = new FormData();
      form.set("file", file);
      return form;
    },
  });
  return response.ok ? null : errorMessage(error);
}
