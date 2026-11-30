import type { Metadata } from "next";
import { Suspense } from "react";

import { ApplicationBoard } from "@/components/application-board";
import { listApplications } from "@/lib/applications";
import { requireApi } from "@/lib/require-api";

export const metadata: Metadata = { title: "Board · ApplyFit" };

async function Board() {
  const applications = await listApplications(await requireApi("/board"));
  return <ApplicationBoard applications={applications} />;
}

export default function BoardPage() {
  return (
    // Reads the session cookie, so it streams in after the static shell.
    <Suspense fallback={<ApplicationBoard />}>
      <Board />
    </Suspense>
  );
}
