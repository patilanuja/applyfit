import { LoaderCircle } from "lucide-react";
import type { Metadata } from "next";
import { io } from "next/cache";
import Link from "next/link";
import { notFound, redirect } from "next/navigation";
import { Suspense } from "react";

import { auth } from "@/auth";
import { AnalyzeButton } from "@/components/analyze-button";
import { RefreshWhile } from "@/components/refresh-while";
import { type Analysis, getAnalysis, isPending } from "@/lib/analyses";
import { createApiClient } from "@/lib/api/client";
import { listApplications } from "@/lib/applications";

export const metadata: Metadata = { title: "Fit analysis · ApplyFit" };

function Waiting({ analysis }: { analysis: Analysis }) {
  return (
    <div
      role="status"
      className="bg-muted/60 flex items-start gap-3 rounded-xl p-4"
    >
      <LoaderCircle
        aria-hidden
        className="text-primary mt-0.5 size-5 shrink-0 animate-spin motion-reduce:animate-none"
      />
      <div className="flex flex-col gap-1">
        <p className="font-medium">
          {analysis.status === "queued"
            ? "Waiting for the analysis to start"
            : "Comparing your resume with the job description"}
        </p>
        <p className="text-muted-foreground text-sm">
          This usually takes under a minute. The page updates by itself.
        </p>
      </div>
    </div>
  );
}

function Failed({ analysis }: { analysis: Analysis }) {
  return (
    <div className="flex flex-col items-start gap-3">
      <div role="alert" className="flex flex-col gap-1">
        <p className="font-medium">The analysis didn&apos;t finish</p>
        <p className="text-muted-foreground text-sm">{analysis.error}</p>
      </div>
      <AnalyzeButton
        applicationId={analysis.application_id}
        label="Try again"
      />
    </div>
  );
}

function Score({ analysis }: { analysis: Analysis }) {
  return (
    <p className="font-heading text-6xl font-[630] tracking-tight tabular-nums">
      {analysis.score}
      <span className="text-muted-foreground text-2xl font-normal">/100</span>
    </p>
  );
}

async function FitAnalysis({
  params,
}: {
  params: PageProps<"/analyses/[id]">["params"];
}) {
  // Auth.js uses crypto before it reads cookies; io() keeps that out of the prerender.
  await io();
  const { id } = await params;
  const session = await auth();
  if (!session?.apiToken) {
    redirect(`/signin?callbackUrl=${encodeURIComponent(`/analyses/${id}`)}`);
  }
  const api = createApiClient(session.apiToken);
  const analysis = await getAnalysis(api, id);
  if (!analysis) {
    notFound();
  }
  const application = (await listApplications(api)).find(
    (a) => a.id === analysis.application_id,
  );
  const pending = isPending(analysis);

  return (
    <>
      <RefreshWhile active={pending} />
      <div className="flex flex-col gap-1">
        <h1 className="font-heading text-2xl font-[630] tracking-tight text-balance sm:text-3xl">
          {application?.role ?? "Fit analysis"}
        </h1>
        {application && (
          <p className="text-muted-foreground">{application.company}</p>
        )}
      </div>
      {pending ? (
        <Waiting analysis={analysis} />
      ) : analysis.status === "failed" ? (
        <Failed analysis={analysis} />
      ) : (
        <Score analysis={analysis} />
      )}
    </>
  );
}

export default function AnalysisPage({ params }: PageProps<"/analyses/[id]">) {
  return (
    <div className="flex max-w-3xl flex-col gap-6">
      <Link
        href="/board"
        className="text-muted-foreground hover:text-foreground w-fit text-sm"
      >
        Back to the board
      </Link>
      {/* Reads the session cookie, so it streams in after the static shell. */}
      <Suspense
        fallback={<div className="bg-muted/60 h-40 animate-pulse rounded-xl" />}
      >
        <FitAnalysis params={params} />
      </Suspense>
    </div>
  );
}
