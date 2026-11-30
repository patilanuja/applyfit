"use server";

import { refresh } from "next/cache";

import { auth } from "@/auth";
import { createApiClient } from "@/lib/api/client";
import { type ActionResult, NO_ANSWER, SIGNED_OUT } from "@/lib/require-api";
import { sendResume } from "@/lib/resumes";

/** Sends the chosen PDF to the API, which makes it the active resume. */
export async function uploadResume(
  _previous: ActionResult | null,
  formData: FormData,
): Promise<ActionResult> {
  const file = formData.get("file");
  if (!(file instanceof File) || file.size === 0) {
    return { ok: false, message: "Choose a PDF to upload." };
  }
  const session = await auth();
  if (!session?.apiToken) {
    return { ok: false, message: SIGNED_OUT };
  }
  let message;
  try {
    message = await sendResume(createApiClient(session.apiToken), file);
  } catch {
    return { ok: false, message: NO_ANSWER };
  }
  if (message) {
    return { ok: false, message };
  }
  refresh();
  return { ok: true };
}
