"use client";

import { useState, useTransition } from "react";

import { analyzeApplication } from "@/app/analyses/actions";
import { Button } from "@/components/ui/button";

/** Starts a fit analysis of the application and opens its page. */
export function AnalyzeButton({
  applicationId,
  label,
  variant,
}: {
  applicationId: string;
  label: string;
  variant?: "default" | "outline";
}) {
  const [pending, startTransition] = useTransition();
  const [error, setError] = useState("");

  return (
    <div className="flex flex-col items-start gap-2">
      <Button
        type="button"
        variant={variant}
        disabled={pending}
        onClick={() => {
          setError("");
          startTransition(async () => {
            // Resolves only when the analysis couldn't start; otherwise it navigates.
            const result = await analyzeApplication(applicationId);
            setError(result?.message ?? "");
          });
        }}
      >
        {pending ? "Starting…" : label}
      </Button>
      <p role="alert" className="text-destructive text-sm empty:hidden">
        {error}
      </p>
    </div>
  );
}
