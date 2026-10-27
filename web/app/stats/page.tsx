import type { Metadata } from "next";
import { io } from "next/cache";
import { redirect } from "next/navigation";
import { Suspense } from "react";

import { auth } from "@/auth";
import { WeeklyChart } from "@/components/weekly-chart";
import { createApiClient } from "@/lib/api/client";
import { applications, formatRate, formatScore, getStats } from "@/lib/stats";

export const metadata: Metadata = { title: "Stats · ApplyFit" };

async function StatsView() {
  // Auth.js uses crypto before it reads cookies; io() keeps that out of the prerender.
  await io();
  const session = await auth();
  if (!session?.apiToken) {
    redirect("/signin?callbackUrl=/stats");
  }
  const stats = await getStats(createApiClient(session.apiToken));
  const added = stats.weekly.reduce((sum, week) => sum + week.count, 0);
  const figures = [
    {
      label: "Added in 8 weeks",
      value: String(added),
      detail: `${applications(stats.applied)} sent so far`,
    },
    {
      label: "Response rate",
      value: formatRate(stats.response_rate),
      detail:
        stats.applied > 0
          ? `${stats.responded} of ${applications(stats.applied)} got an interview, offer or rejection`
          : "Move an application to Applied to start counting",
    },
    {
      label: "Average fit score",
      value: formatScore(stats.average_fit_score),
      detail:
        stats.analyzed > 0
          ? `Latest score of ${applications(stats.analyzed)}, out of 100`
          : "Analyze an application to see a score",
    },
  ];

  return (
    <>
      <dl className="grid gap-x-10 gap-y-6 sm:grid-cols-3">
        {figures.map((figure) => (
          <div key={figure.label} className="flex flex-col gap-1">
            <dt className="text-sm font-medium">{figure.label}</dt>
            <dd className="font-heading text-4xl font-[630] tracking-tight tabular-nums">
              {figure.value}
            </dd>
            <dd className="text-muted-foreground text-sm text-pretty">
              {figure.detail}
            </dd>
          </div>
        ))}
      </dl>
      <section aria-labelledby="weekly" className="flex flex-col gap-4">
        <h2 id="weekly" className="font-[630]">
          Applications added per week
        </h2>
        <WeeklyChart weekly={stats.weekly} />
      </section>
    </>
  );
}

export default function StatsPage() {
  return (
    <div className="flex max-w-3xl flex-col gap-10">
      <h1 className="font-heading text-2xl font-[630] tracking-tight sm:text-3xl">
        Stats
      </h1>
      {/* Reads the session cookie, so it streams in after the static shell. */}
      <Suspense
        fallback={<div className="bg-muted/60 h-80 animate-pulse rounded-xl" />}
      >
        <StatsView />
      </Suspense>
    </div>
  );
}
