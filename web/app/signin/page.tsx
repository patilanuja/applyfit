import type { Metadata } from "next";
import { Suspense } from "react";

import { signIn } from "@/auth";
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
  const { callbackUrl } = await searchParams;
  const redirectTo = typeof callbackUrl === "string" ? callbackUrl : "/";
  return (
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
      <CardContent>
        <Suspense
          fallback={
            <Button className="w-full" disabled>
              Sign in with GitHub
            </Button>
          }
        >
          <SignInForm searchParams={searchParams} />
        </Suspense>
      </CardContent>
    </Card>
  );
}
