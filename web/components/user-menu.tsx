import { io } from "next/cache";
import Image from "next/image";
import Link from "next/link";

import { auth } from "@/auth";
import { buttonVariants } from "@/components/ui/button";

const NAV = [
  ["/board", "Board"],
  ["/resume", "Resume"],
  ["/stats", "Stats"],
] as const;

const navLink = buttonVariants({
  variant: "ghost",
  className: "text-[15px] max-sm:px-1.5",
});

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
      {NAV.map(([href, label]) => (
        <Link key={href} href={href} className={navLink}>
          {label}
        </Link>
      ))}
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
      <Link href="/signout" className={navLink}>
        Sign out
      </Link>
    </div>
  );
}
