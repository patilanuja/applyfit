"use client";

import { LoadError } from "@/components/load-error";

export default function StatsError({ retry }: { retry: () => void }) {
  return <LoadError what="your stats" retry={retry} />;
}
