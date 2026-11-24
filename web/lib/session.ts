/**
 * The session as Auth.js serves it to the browser, minus the API token. Only
 * the server calls the API, so a script on the page has no use for it.
 */
export async function withoutApiToken(response: Response): Promise<Response> {
  if (!response.ok) {
    return response;
  }
  // null when signed out.
  const session: Record<string, unknown> | null = await response.json();
  if (session) {
    delete session.apiToken;
  }
  const headers = new Headers(response.headers);
  // The body is shorter now; Response.json sets its own.
  headers.delete("content-length");
  return Response.json(session, { status: response.status, headers });
}
