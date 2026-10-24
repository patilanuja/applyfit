"use client";

import { useSyncExternalStore } from "react";

import {
  type Application,
  dueFollowUps,
  lateness,
  localToday,
} from "@/lib/applications";

const noChanges = () => () => {};

/** Follow-ups due today or overdue, by the browser's date; each opens its application. */
export function DueFollowUps({
  applications,
  openAction,
}: {
  applications: Application[];
  openAction: (application: Application) => void;
}) {
  // The server doesn't know the visitor's time zone, so the list renders in the browser.
  const today = useSyncExternalStore(noChanges, localToday, () => null);
  const due = today ? dueFollowUps(applications, today) : [];
  if (!today || due.length === 0) {
    return null;
  }
  return (
    <section aria-labelledby="due-today" className="flex flex-col gap-2">
      <h2
        id="due-today"
        className="flex items-baseline gap-2 px-1 text-sm font-medium"
      >
        Due today
        <span className="text-muted-foreground font-normal tabular-nums">
          {due.length}
        </span>
      </h2>
      <ul className="divide-y rounded-xl border">
        {due.map((application) => {
          const late = lateness(application.follow_up_on!, today);
          return (
            <li key={application.id}>
              <button
                type="button"
                onClick={() => openAction(application)}
                className="hover:bg-muted/60 focus-visible:ring-ring/50 flex w-full items-baseline gap-x-4 gap-y-0.5 px-4 py-2.5 text-left text-sm outline-none first:rounded-t-xl last:rounded-b-xl focus-visible:ring-3 max-sm:flex-wrap"
              >
                <span className="font-medium">{application.company}</span>
                <span className="text-muted-foreground min-w-0 flex-1 truncate">
                  {application.role}
                </span>
                <span
                  className={
                    late === "Today"
                      ? "text-muted-foreground"
                      : "font-medium text-rose-700 dark:text-rose-400"
                  }
                >
                  {late}
                </span>
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
