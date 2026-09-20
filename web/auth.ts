import { decodeJwt } from "jose";
import NextAuth from "next-auth";
import Credentials from "next-auth/providers/credentials";
import GitHub from "next-auth/providers/github";

import { fetchGuestToken, mintApiToken } from "@/lib/api-token";

// Get a new API token when less than this many seconds are left on the old one.
const REFRESH_MARGIN_SECONDS = 60;

// Reads AUTH_SECRET, AUTH_GITHUB_ID and AUTH_GITHUB_SECRET from the environment.
export const { handlers, auth, signIn, signOut } = NextAuth({
  providers: [
    GitHub,
    // "Try as guest": the API issues a token for its shared guest account.
    Credentials({
      id: "guest",
      name: "Guest",
      credentials: {},
      async authorize() {
        try {
          return {
            id: "guest",
            name: "Guest",
            apiToken: await fetchGuestToken(),
          };
        } catch {
          return null;
        }
      },
    }),
  ],
  pages: { signIn: "/signin", signOut: "/signout" },
  callbacks: {
    async jwt({ token, account, user }) {
      if (account?.provider === "github") {
        token.githubId = account.providerAccountId;
      }
      if (account?.provider === "guest") {
        token.isGuest = true;
        token.apiToken = user.apiToken;
      }

      const now = Math.floor(Date.now() / 1000);
      const expires = token.apiToken
        ? decodeJwt(token.apiToken).exp
        : undefined;
      if (expires && expires - now >= REFRESH_MARGIN_SECONDS) {
        return token;
      }

      if (token.githubId) {
        token.apiToken = await mintApiToken(
          {
            sub: `github:${token.githubId}`,
            name: token.name,
            email: token.email,
            picture: token.picture,
          },
          process.env.AUTH_SECRET ?? "",
          now,
        );
      } else if (token.isGuest) {
        token.apiToken = await fetchGuestToken();
      }
      return token;
    },
    session({ session, token }) {
      session.apiToken = token.apiToken;
      return session;
    },
  },
});
