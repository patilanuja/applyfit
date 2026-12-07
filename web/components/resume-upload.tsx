"use client";

import { useActionState, useState } from "react";

import { uploadResume } from "@/app/resume/actions";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { MAX_RESUME_BYTES, MAX_RESUME_MB } from "@/lib/resumes";

export function ResumeUpload({ replacing }: { replacing: boolean }) {
  const [result, formAction, pending] = useActionState(uploadResume, null);
  // Checked before sending, so a file over the limit never leaves the browser.
  const [tooLarge, setTooLarge] = useState(false);
  const error = tooLarge
    ? `The file must be ${MAX_RESUME_MB} MB or smaller`
    : result && !result.ok && result.message;

  return (
    <form action={formAction} className="flex flex-col gap-2">
      <Label htmlFor="resume-file">
        {replacing ? "Replace your resume" : "Upload your resume"}
      </Label>
      <div className="flex flex-wrap items-center gap-2">
        <Input
          id="resume-file"
          name="file"
          type="file"
          accept="application/pdf,.pdf"
          aria-invalid={error ? true : undefined}
          aria-describedby="resume-file-hint"
          onChange={(event) => {
            const file = event.currentTarget.files?.[0];
            setTooLarge(!!file && file.size > MAX_RESUME_BYTES);
          }}
          className="h-9 max-w-sm py-1.5"
        />
        <Button type="submit" size="lg" disabled={pending || tooLarge}>
          {pending ? "Uploading…" : "Upload PDF"}
        </Button>
      </div>
      <p id="resume-file-hint" className="text-muted-foreground text-sm">
        A PDF with selectable text, up to {MAX_RESUME_MB} MB. Only its text is
        kept.
      </p>
      <p role="alert" className="text-destructive text-sm empty:hidden">
        {error}
      </p>
      <p role="status" className="sr-only">
        {result?.ok && "Resume uploaded."}
      </p>
    </form>
  );
}
