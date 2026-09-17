import NextAuth from "next-auth";
import GitHub from "next-auth/providers/github";

import { API_TOKEN_TTL_SECONDS, mintApiToken } from "@/lib/api-token";

// Mint a new API token when less than this many seconds are left on the old one.
const REFRESH_MARGIN_SECONDS = 60;

// Reads AUTH_SECRET, AUTH_GITHUB_ID and AUTH_GITHUB_SECRET from the environment.
export const { handlers, auth, signIn, signOut } = NextAuth({
  providers: [GitHub],
  pages: { signIn: "/signin", signOut: "/signout" },
  callbacks: {
    async jwt({ token, account }) {
      if (account?.provider === "github") {
        token.githubId = account.providerAccountId;
      }
      const now = Math.floor(Date.now() / 1000);
      const expiresSoon =
        !token.apiTokenExpires ||
        token.apiTokenExpires - now < REFRESH_MARGIN_SECONDS;
      if (token.githubId && expiresSoon) {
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
        token.apiTokenExpires = now + API_TOKEN_TTL_SECONDS;
      }
      return token;
    },
    session({ session, token }) {
      session.apiToken = token.apiToken;
      return session;
    },
  },
});
