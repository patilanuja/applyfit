import { io } from "next/cache";
import Image from "next/image";
import Link from "next/link";

import { auth } from "@/auth";
import { buttonVariants } from "@/components/ui/button";

export async function UserMenu() {
  // Auth.js uses crypto before it reads cookies; io() keeps that out of the prerender.
  await io();
  const session = await auth();
  const user = session?.user;

  if (!user) {
    return (
      <Link href="/signin" className={buttonVariants({ size: "sm" })}>
        Sign in
      </Link>
    );
  }

  return (
    <div className="flex items-center gap-3 text-sm">
      <Link
        href="/board"
        className={buttonVariants({ variant: "ghost", size: "sm" })}
      >
        Board
      </Link>
      {user.image && (
        <Image
          src={user.image}
          alt=""
          width={28}
          height={28}
          className="rounded-full"
        />
      )}
      <span className="hidden sm:inline">{user.name}</span>
      <Link
        href="/signout"
        className={buttonVariants({ variant: "ghost", size: "sm" })}
      >
        Sign out
      </Link>
    </div>
  );
}
