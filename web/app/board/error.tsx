"use client";

import { LoadError } from "@/components/load-error";

export default function BoardError({ retry }: { retry: () => void }) {
  return <LoadError what="your applications" retry={retry} />;
}
