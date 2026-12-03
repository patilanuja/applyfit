import type { Metadata } from "next";
import { io } from "next/cache";
import { redirect } from "next/navigation";
import { Suspense } from "react";

import { auth } from "@/auth";
import { LocalDate } from "@/components/local-date";
import { ResumeUpload } from "@/components/resume-upload";
import { createApiClient } from "@/lib/api/client";
import { getActiveResume } from "@/lib/resumes";

export const metadata: Metadata = { title: "Resume · ApplyFit" };

async function ActiveResume() {
  // Auth.js uses crypto before it reads cookies; io() keeps that out of the prerender.
  await io();
  const session = await auth();
  if (!session?.apiToken) {
    redirect("/signin?callbackUrl=/resume");
  }
  const resume = await getActiveResume(createApiClient(session.apiToken));

  if (!resume) {
    return (
      <>
        <ResumeUpload replacing={false} />
        <p className="text-muted-foreground max-w-prose">
          Fit analyses compare this resume with each job description, so upload
          the one you send out.
        </p>
      </>
    );
  }
  return (
    <>
      <ResumeUpload replacing />
      <section aria-labelledby="resume-text" className="flex flex-col gap-2">
        <div className="flex flex-wrap items-baseline justify-between gap-x-4">
          <h2 id="resume-text" className="font-[630]">
            {resume.filename}
          </h2>
          <p className="text-muted-foreground text-sm tabular-nums">
            Uploaded <LocalDate value={resume.created_at} /> ·{" "}
            {resume.raw_text.length.toLocaleString("en-US")} characters
          </p>
        </div>
        <p className="text-muted-foreground text-sm">
          This is the text fit analyses read. If something is missing, the PDF
          may store it as an image.
        </p>
        <pre className="bg-muted/60 max-h-[32rem] overflow-auto rounded-xl p-4 font-sans text-sm leading-relaxed whitespace-pre-wrap">
          {resume.raw_text}
        </pre>
      </section>
    </>
  );
}

export default function ResumePage() {
  return (
    <div className="flex max-w-3xl flex-col gap-6">
      <h1 className="font-heading text-2xl font-[630] tracking-tight sm:text-3xl">
        Resume
      </h1>
      {/* Reads the session cookie, so it streams in after the static shell. */}
      <Suspense
        fallback={<div className="bg-muted/60 h-40 animate-pulse rounded-xl" />}
      >
        <ActiveResume />
      </Suspense>
    </div>
  );
}
