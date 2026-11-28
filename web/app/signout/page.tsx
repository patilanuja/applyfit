import { cn } from "cn";
import type { Metadata } from "next";
import Link from "next/link";

import { signOut } from "@/auth";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

export const metadata: Metadata = { title: "Sign out · ApplyFit" };

export default function SignOutPage() {
  return (
    <Card className="mx-auto w-full max-w-sm">
      <CardHeader>
        <CardTitle>Sign out</CardTitle>
        <CardDescription>Are you sure you want to sign out?</CardDescription>
      </CardHeader>
      <CardFooter className="justify-end gap-2">
        <Link href="/" className={cn(buttonVariants({ variant: "outline" }))}>
          Cancel
        </Link>
        <form
          action={async () => {
            "use server";
            await signOut({ redirectTo: "/" });
          }}
        >
          <Button type="submit">Sign out</Button>
        </form>
      </CardFooter>
    </Card>
  );
}
