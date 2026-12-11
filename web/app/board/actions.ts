"use server";

import { refresh } from "next/cache";

import { auth } from "@/auth";
import { apiError, createApiClient, errorMessage } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import {
  type ApplicationStatus,
  type FormErrors,
  type FormValues,
  WEB_LINK,
  readApplicationForm,
} from "@/lib/applications";

export type ActionResult = { ok: true } | { ok: false; message: string };

export type SaveResult =
  | { ok: true }
  | { ok: false; message: string; errors: FormErrors; values: FormValues };

export type ImportResult =
  | { ok: true; job: components["schemas"]["ImportedJob"] }
  | { ok: false; message: string };

/** Moves an application to another column; the API logs it as a status event. */
export async function moveApplication(
  id: string,
  status: ApplicationStatus,
): Promise<ActionResult> {
  const session = await auth();
  if (!session?.apiToken) {
    return { ok: false, message: "You're signed out. Sign in again." };
  }
  let error, response;
  try {
    ({ error, response } = await createApiClient(session.apiToken).PATCH(
      "/api/v1/applications/{application_id}",
      { params: { path: { application_id: id } }, body: { status } },
    ));
  } catch {
    // No refresh: reloading the board would fail the same way.
    return { ok: false, message: "The API didn't respond. Try again." };
  }
  // Even after a refusal, so the board shows what the API really holds.
  refresh();
  if (!response.ok) {
    return { ok: false, message: errorMessage(error) };
  }
  return { ok: true };
}

/** Creates an application, or with an `id` replaces its fields with the form's. */
export async function saveApplication(
  id: string | null,
  formData: FormData,
): Promise<SaveResult> {
  const { values, errors, body } = readApplicationForm(formData);
  const fail = (message: string, errors: FormErrors = {}): SaveResult => ({
    ok: false,
    message,
    errors,
    values,
  });
  if (Object.keys(errors).length > 0) {
    return fail("Check the highlighted fields.", errors);
  }

  const session = await auth();
  if (!session?.apiToken) {
    return fail("You're signed out. Sign in again.");
  }
  const api = createApiClient(session.apiToken);
  let error, response;
  try {
    ({ error, response } = id
      ? await api.PATCH("/api/v1/applications/{application_id}", {
          params: { path: { application_id: id } },
          body,
        })
      : await api.POST("/api/v1/applications", { body }));
  } catch {
    return fail("The API didn't respond. Try again.");
  }
  // Even after a refusal: the application may have been deleted elsewhere.
  refresh();
  if (!response.ok) {
    // The API names fields as the form does, so its details land on them.
    const details = apiError(error)?.details ?? [];
    if (details.length === 0) {
      return fail(errorMessage(error));
    }
    return fail(
      "Check the highlighted fields.",
      Object.fromEntries(
        details.map((d) => [
          d.field,
          d.message.charAt(0).toUpperCase() + d.message.slice(1),
        ]),
      ),
    );
  }
  return { ok: true };
}

/** Reads a job posting from its link, to fill the form with. Saves nothing. */
export async function importJob(url: string): Promise<ImportResult> {
  if (!WEB_LINK.test(url)) {
    return {
      ok: false,
      message: "Enter a link that starts with http:// or https://.",
    };
  }
  const session = await auth();
  if (!session?.apiToken) {
    return { ok: false, message: "You're signed out. Sign in again." };
  }
  let data, error, response;
  try {
    ({ data, error, response } = await createApiClient(session.apiToken).POST(
      "/api/v1/applications/import",
      { body: { url } },
    ));
  } catch {
    return { ok: false, message: "The API didn't respond. Try again." };
  }
  if (!response.ok || !data) {
    return { ok: false, message: errorMessage(error) };
  }
  return { ok: true, job: data };
}

/** Deletes an application, with its status history and fit analyses. */
export async function deleteApplication(id: string): Promise<ActionResult> {
  const session = await auth();
  if (!session?.apiToken) {
    return { ok: false, message: "You're signed out. Sign in again." };
  }
  let error, response;
  try {
    ({ error, response } = await createApiClient(session.apiToken).DELETE(
      "/api/v1/applications/{application_id}",
      { params: { path: { application_id: id } } },
    ));
  } catch {
    return { ok: false, message: "The API didn't respond. Try again." };
  }
  refresh();
  // Not found: it's gone already, which is what was asked.
  if (!response.ok && response.status !== 404) {
    return { ok: false, message: errorMessage(error) };
  }
  return { ok: true };
}
