"use server";

import { refresh } from "next/cache";

import { auth } from "@/auth";
import { createApiClient } from "@/lib/api/client";
import type { ApplicationStatus } from "@/lib/applications";

export type ActionResult = { ok: true } | { ok: false; message: string };

/** Moves an application to another column; the API logs it as a status event. */
export async function moveApplication(
  id: string,
  status: ApplicationStatus,
): Promise<ActionResult> {
  const session = await auth();
  if (!session?.apiToken) {
    return { ok: false, message: "You're signed out. Sign in again." };
  }
  let error;
  try {
    ({ error } = await createApiClient(session.apiToken).PATCH(
      "/api/v1/applications/{application_id}",
      { params: { path: { application_id: id } }, body: { status } },
    ));
  } catch {
    // No refresh: reloading the board would fail the same way.
    return { ok: false, message: "The API didn't respond. Try again." };
  }
  // Even after a refusal, so the board shows what the API really holds.
  refresh();
  if (error) {
    return { ok: false, message: error.error.message };
  }
  return { ok: true };
}
