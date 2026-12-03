"use client";

import { useSyncExternalStore } from "react";

import { formatDate } from "@/lib/applications";

const localFormat = new Intl.DateTimeFormat("en-US", {
  month: "short",
  day: "numeric",
});

// The time zone never changes while the page is open.
const subscribe = () => () => {};

/**
 * A timestamp's day in the viewer's time zone. The server doesn't know it, so
 * it renders the UTC day, which the browser replaces once it hydrates.
 */
export function LocalDate({ value }: { value: string }) {
  const day = useSyncExternalStore(
    subscribe,
    () => localFormat.format(new Date(value)),
    () => formatDate(value),
  );
  return <time dateTime={value}>{day}</time>;
}
