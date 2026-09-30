import { io } from "next/cache";
import Link from "next/link";

import { auth } from "@/auth";
import { GuestButton } from "@/components/guest-button";
import { buttonVariants } from "@/components/ui/button";

/** The home page's next step: sign in, or open the board once signed in. */
export async function SignInActions() {
  // Auth.js uses crypto before it reads cookies; io() keeps that out of the prerender.
  await io();
  const session = await auth();
  if (session?.user) {
    return (
      <div className="mt-2 flex flex-wrap gap-2">
        <Link href="/board" className={buttonVariants({ size: "lg" })}>
          Open your board
        </Link>
      </div>
    );
  }
  return (
    <div className="mt-2 flex flex-wrap gap-2">
      <Link href="/signin" className={buttonVariants({ size: "lg" })}>
        Sign in with GitHub
      </Link>
      <GuestButton size="lg" />
    </div>
  );
}
