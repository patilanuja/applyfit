import "next-auth/jwt";

declare module "next-auth" {
  interface Session {
    /** HS256 token for the FastAPI backend, sent as `Authorization: Bearer`. */
    apiToken?: string;
  }

  interface User {
    /** Set by the guest provider, which gets its token from the API. */
    apiToken?: string;
  }
}

declare module "next-auth/jwt" {
  interface JWT {
    githubId?: string;
    isGuest?: boolean;
    apiToken?: string;
  }
}
