import { io } from "next/cache";
import Link from "next/link";

import { auth } from "@/auth";
import { GuestButton } from "@/components/guest-button";
import { buttonVariants } from "@/components/ui/button";

/** Sign-in buttons for the home page, shown only to signed-out visitors. */
export async function SignInActions() {
  // Auth.js uses crypto before it reads cookies; io() keeps that out of the prerender.
  await io();
  const session = await auth();
  if (session?.user) {
    return null;
  }
  return (
    <div className="mt-2 flex gap-2">
      <Link href="/signin" className={buttonVariants()}>
        Sign in with GitHub
      </Link>
      <GuestButton />
    </div>
  );
}
