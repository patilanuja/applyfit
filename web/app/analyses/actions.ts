"use server";

import { redirect } from "next/navigation";

import { auth } from "@/auth";
import { startAnalysis } from "@/lib/analyses";
import { createApiClient } from "@/lib/api/client";

export type AnalyzeResult = { ok: false; message: string };

/** Starts a fit analysis and opens its page; returns why if it can't start. */
export async function analyzeApplication(
  applicationId: string,
): Promise<AnalyzeResult> {
  const session = await auth();
  if (!session?.apiToken) {
    return { ok: false, message: "You're signed out. Sign in again." };
  }
  let result;
  try {
    result = await startAnalysis(
      createApiClient(session.apiToken),
      applicationId,
    );
  } catch {
    return { ok: false, message: "The API didn't respond. Try again." };
  }
  if (!result.ok) {
    return result;
  }
  // Outside the try: redirect() works by throwing.
  redirect(`/analyses/${result.id}`);
}
