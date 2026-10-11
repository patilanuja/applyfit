"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

// How often a pending analysis is checked.
const POLL_MS = 2000;

/** Re-renders the page from the server every 2 s while `active` is true. */
export function RefreshWhile({ active }: { active: boolean }) {
  const router = useRouter();
  useEffect(() => {
    if (!active) {
      return;
    }
    const timer = setInterval(() => router.refresh(), POLL_MS);
    return () => clearInterval(timer);
  }, [active, router]);
  return null;
}
