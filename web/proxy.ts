// Runs Auth.js before every page and server action, so a refreshed API token is
// saved in the session cookie. auth() in a page or action can't set cookies:
// without this, each request after the token's first refresh made a new one.
export { auth as proxy } from "@/auth";

export const config = {
  // Not Auth.js's own routes, build files or icons.
  matcher: [
    "/((?!api/auth|_next/static|_next/image|favicon.ico|icon.svg|apple-icon.png).*)",
  ],
};
