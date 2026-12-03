import type { Metadata } from "next";
import { Suspense } from "react";

import { signIn } from "@/auth";
import { GuestButton } from "@/components/guest-button";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

export const metadata: Metadata = { title: "Sign in · ApplyFit" };

async function SignInForm({
  searchParams,
}: Pick<PageProps<"/signin">, "searchParams">) {
  // Auth.js only follows same-origin redirects, so callbackUrl is safe to pass on.
  const { callbackUrl, error } = await searchParams;
  const redirectTo = typeof callbackUrl === "string" ? callbackUrl : "/";
  return (
    <>
      {error && (
        <p role="alert" className="text-destructive text-sm">
          {error === "CredentialsSignin"
            ? "Guest login is unavailable right now. The API may be waking up, so try again in a minute."
            : "Sign-in failed. Please try again."}
        </p>
      )}
      <form
        action={async () => {
          "use server";
          await signIn("github", { redirectTo });
        }}
      >
        <Button type="submit" className="w-full">
          Sign in with GitHub
        </Button>
      </form>
      <GuestButton className="w-full" redirectTo={redirectTo} />
    </>
  );
}

export default function SignInPage({ searchParams }: PageProps<"/signin">) {
  return (
    <Card className="mx-auto w-full max-w-sm">
      <CardHeader>
        <CardTitle>Sign in to ApplyFit</CardTitle>
        <CardDescription>
          Use your GitHub account. We only read your name, email and avatar.
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-2">
        <Suspense
          fallback={
            <>
              <Button className="w-full" disabled>
                Sign in with GitHub
              </Button>
              <Button variant="outline" className="w-full" disabled>
                Try as guest
              </Button>
            </>
          }
        >
          <SignInForm searchParams={searchParams} />
        </Suspense>
      </CardContent>
    </Card>
  );
}
