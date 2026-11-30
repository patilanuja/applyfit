import { io } from "next/cache";
import { redirect } from "next/navigation";

import { auth } from "@/auth";
import { createApiClient } from "@/lib/api/client";

/** A client for the signed-in user; a signed-out visitor goes to sign in and back. */
export async function requireApi(callbackPath: string) {
  // Auth.js uses crypto before it reads cookies; io() keeps that out of the prerender.
  await io();
  const session = await auth();
  if (!session?.apiToken) {
    redirect(`/signin?callbackUrl=${encodeURIComponent(callbackPath)}`);
  }
  return createApiClient(session.apiToken);
}

// What the server actions tell the user.
export const SIGNED_OUT = "You're signed out. Sign in again.";
export const NO_ANSWER = "The API didn't respond. Try again.";

export type ActionResult = { ok: true } | { ok: false; message: string };
