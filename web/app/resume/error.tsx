"use client";

import { LoadError } from "@/components/load-error";

export default function ResumeError({ retry }: { retry: () => void }) {
  return <LoadError what="your resume" retry={retry} />;
}
