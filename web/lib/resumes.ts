import { type createApiClient, errorMessage } from "./api/client";
import type { components } from "@/lib/api/schema";

type ApiClient = ReturnType<typeof createApiClient>;

export type Resume = components["schemas"]["ResumeOut"];

// The API's limit; checked in the browser too, so a big file isn't sent at all.
export const MAX_RESUME_BYTES = 2 * 1024 * 1024;

/** The user's active resume, or null before the first upload. */
export async function getActiveResume(api: ApiClient): Promise<Resume | null> {
  const { data, error, response } = await api.GET("/api/v1/resumes/active");
  if (response.status === 404) {
    return null;
  }
  if (error) {
    throw new Error(error.error.message);
  }
  return data;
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
