import type { Metadata } from "next";
import { io } from "next/cache";
import { redirect } from "next/navigation";
import { Suspense } from "react";

import { auth } from "@/auth";
import { ApplicationBoard } from "@/components/application-board";
import { createApiClient } from "@/lib/api/client";
import { listApplications } from "@/lib/applications";

export const metadata: Metadata = { title: "Board · ApplyFit" };

async function Board() {
  // Auth.js uses crypto before it reads cookies; io() keeps that out of the prerender.
  await io();
  const session = await auth();
  if (!session?.apiToken) {
    redirect("/signin?callbackUrl=/board");
  }
  const applications = await listApplications(
    createApiClient(session.apiToken),
  );
  return <ApplicationBoard applications={applications} />;
}

export default function BoardPage() {
  return (
    <div className="flex flex-col gap-6">
      <h1 className="font-heading text-2xl font-semibold tracking-tight">
        Applications
      </h1>
      {/* Reads the session cookie, so it streams in after the static shell. */}
      <Suspense fallback={<ApplicationBoard />}>
        <Board />
      </Suspense>
    </div>
  );
}
