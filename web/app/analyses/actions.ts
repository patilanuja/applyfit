"use server";

import { redirect } from "next/navigation";

import { auth } from "@/auth";
import { startAnalysis } from "@/lib/analyses";
import { createApiClient } from "@/lib/api/client";
import { NO_ANSWER, SIGNED_OUT } from "@/lib/require-api";

export type AnalyzeResult = { ok: false; message: string };

/** Starts a fit analysis and opens its page; returns why if it can't start. */
export async function analyzeApplication(
  applicationId: string,
): Promise<AnalyzeResult> {
  const session = await auth();
  if (!session?.apiToken) {
    return { ok: false, message: SIGNED_OUT };
  }
  let result;
  try {
    result = await startAnalysis(
      createApiClient(session.apiToken),
      applicationId,
    );
  } catch {
    return { ok: false, message: NO_ANSWER };
  }
  if (!result.ok) {
    return result;
  }
  // Outside the try: redirect() works by throwing.
  redirect(`/analyses/${result.id}`);
}
