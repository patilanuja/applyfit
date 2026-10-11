"use client";

import { Button } from "@/components/ui/button";

export default function AnalysisError({ retry }: { retry: () => void }) {
  return (
    <div role="alert" className="flex flex-col items-start gap-3">
      <h1 className="font-heading text-2xl font-semibold tracking-tight">
        Couldn&apos;t load this analysis
      </h1>
      <p className="text-muted-foreground text-sm">
        The API may be waking up. Try again in a minute.
      </p>
      <Button onClick={retry}>Try again</Button>
    </div>
  );
}
