import "next-auth/jwt";

declare module "next-auth" {
  interface Session {
    /** HS256 token for the FastAPI backend, sent as `Authorization: Bearer`. */
    apiToken?: string;
  }
}

declare module "next-auth/jwt" {
  interface JWT {
    githubId?: string;
    apiToken?: string;
    apiTokenExpires?: number;
  }
}
