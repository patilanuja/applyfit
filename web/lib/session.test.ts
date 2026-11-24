import { describe, expect, it } from "vitest";

import { withoutApiToken } from "./session";

describe("withoutApiToken", () => {
  it("leaves the API token out of the session", async () => {
    const session = {
      user: { name: "Guest" },
      expires: "2026-12-01",
      apiToken: "secret",
    };
    const response = Response.json(session, {
      headers: { "set-cookie": "authjs.session-token=new; Path=/" },
    });

    const sent = await withoutApiToken(response);

    expect(await sent.json()).toEqual({
      user: { name: "Guest" },
      expires: "2026-12-01",
    });
    // A refreshed session cookie still reaches the browser.
    expect(sent.headers.get("set-cookie")).toBe(
      "authjs.session-token=new; Path=/",
    );
  });

  it("passes on a signed-out session", async () => {
    const sent = await withoutApiToken(Response.json(null));

    expect(await sent.json()).toBeNull();
  });
});
