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
    <div className="flex items-center gap-2 text-[15px]">
      <Link
        href="/board"
        className={buttonVariants({
          variant: "ghost",
          className: "text-[15px] max-sm:px-1.5",
        })}
      >
        Board
      </Link>
      <Link
        href="/resume"
        className={buttonVariants({
          variant: "ghost",
          className: "text-[15px] max-sm:px-1.5",
        })}
      >
        Resume
      </Link>
      <Link
        href="/stats"
        className={buttonVariants({
          variant: "ghost",
          className: "text-[15px] max-sm:px-1.5",
        })}
      >
        Stats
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
      <span className="text-muted-foreground hidden sm:inline">
        {user.name}
      </span>
      <Link
        href="/signout"
        className={buttonVariants({
          variant: "ghost",
          className: "text-[15px] max-sm:px-1.5",
        })}
      >
        Sign out
      </Link>
    </div>
  );
}
