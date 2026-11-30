"use client";

import { LoadError } from "@/components/load-error";

export default function AnalysisError({ retry }: { retry: () => void }) {
  return <LoadError what="this analysis" retry={retry} />;
}
