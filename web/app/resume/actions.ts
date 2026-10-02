"use server";

import { refresh } from "next/cache";

import { auth } from "@/auth";
import { createApiClient } from "@/lib/api/client";
import { sendResume } from "@/lib/resumes";

export type UploadResult = { ok: true } | { ok: false; message: string };

/** Sends the chosen PDF to the API, which makes it the active resume. */
export async function uploadResume(
  _previous: UploadResult | null,
  formData: FormData,
): Promise<UploadResult> {
  const file = formData.get("file");
  if (!(file instanceof File) || file.size === 0) {
    return { ok: false, message: "Choose a PDF to upload." };
  }
  const session = await auth();
  if (!session?.apiToken) {
    return { ok: false, message: "You're signed out. Sign in again." };
  }
  let message;
  try {
    message = await sendResume(createApiClient(session.apiToken), file);
  } catch {
    return { ok: false, message: "The API didn't respond. Try again." };
  }
  if (message) {
    return { ok: false, message };
  }
  refresh();
  return { ok: true };
}
