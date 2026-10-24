"use client";

import {
  type KeyboardEvent,
  startTransition,
  useEffect,
  useOptimistic,
  useRef,
  useState,
} from "react";

import { Plus } from "lucide-react";

import { moveApplication } from "@/app/board/actions";
import { ApplicationCard } from "@/components/application-card";
import { ApplicationDialog } from "@/components/application-dialog";
import { DueFollowUps } from "@/components/due-follow-ups";
import { Button } from "@/components/ui/button";
import {
  type Application,
  type ApplicationStatus,
  STATUSES,
} from "@/lib/applications";

type Move = { id: string; status: ApplicationStatus };

// A marker per stage, so the columns can be told apart at a glance.
const STATUS_DOTS: Record<ApplicationStatus, string> = {
  saved: "bg-zinc-400",
  applied: "bg-sky-600",
  interview: "bg-amber-500",
  offer: "bg-emerald-600",
  rejected: "bg-rose-500",
};

// Arrow keys move a focused card one column over.
const KEY_STEPS: Record<string, number> = { ArrowLeft: -1, ArrowRight: 1 };

/** Without `applications`, shows the empty columns while they load. */
export function ApplicationBoard({
  applications,
}: {
  applications?: Application[];
}) {
  // Moved cards show in their new column until the server's next render arrives.
  const [shown, showMove] = useOptimistic(applications, (current, move: Move) =>
    current?.map((a) => (a.id === move.id ? { ...a, status: move.status } : a)),
  );
  const [dragged, setDragged] = useState<Application | null>(null);
  const [over, setOver] = useState<ApplicationStatus | null>(null);
  // The error stays until the next move; successful moves are only read out.
  const [error, setError] = useState("");
  const [announcement, setAnnouncement] = useState("");
  // Kept after closing, so the title doesn't change while the dialog fades out.
  const [dialog, setDialog] = useState<{
    open: boolean;
    application?: Application;
  }>({ open: false });

  // A moved card mounts in another list, so focus has to follow it there.
  const refocus = useRef<string | null>(null);
  useEffect(() => {
    if (refocus.current) {
      document
        .querySelector<HTMLElement>(
          `[data-application-id="${refocus.current}"]`,
        )
        ?.focus();
      refocus.current = null;
    }
  }, [shown]);

  function move(application: Application, status: ApplicationStatus) {
    if (application.status === status) {
      return;
    }
    const label = STATUSES.find((s) => s.value === status)?.label;
    setError("");
    startTransition(async () => {
      showMove({ id: application.id, status });
      const result = await moveApplication(application.id, status);
      startTransition(() => {
        if (result.ok) {
          setAnnouncement(`Moved ${application.company} to ${label}.`);
        } else {
          setError(`Couldn't move ${application.company}: ${result.message}`);
        }
      });
    });
  }

  function saved() {
    if (dialog.application) {
      // Its status may have changed, which moves it to another column.
      refocus.current = dialog.application.id;
    }
    setDialog({ ...dialog, open: false });
    setAnnouncement("Application saved.");
  }

  function cardKeys(event: KeyboardEvent, application: Application) {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      setDialog({ open: true, application });
      return;
    }
    const step = KEY_STEPS[event.key];
    const index = STATUSES.findIndex((s) => s.value === application.status);
    const target = step && STATUSES[index + step];
    if (target) {
      event.preventDefault();
      refocus.current = application.id;
      move(application, target.value);
    }
  }

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
        <h1 className="font-heading text-2xl font-[630] tracking-tight sm:text-3xl">
          Applications
        </h1>
        <div className="flex items-center gap-4">
          {shown && (
            <p className="text-muted-foreground text-sm tabular-nums">
              {shown.length === 1
                ? "1 application"
                : `${shown.length} applications`}
            </p>
          )}
          <Button
            size="lg"
            disabled={!shown}
            onClick={() => setDialog({ open: true })}
          >
            <Plus data-icon="inline-start" />
            Add application
          </Button>
        </div>
      </div>
      {shown && (
        <DueFollowUps
          applications={shown}
          openAction={(application) => setDialog({ open: true, application })}
        />
      )}
      <div className="flex flex-col gap-3">
        <p role="alert" className="text-destructive text-sm empty:hidden">
          {error}
        </p>
        <p role="status" className="sr-only">
          {announcement}
        </p>
        <p id="move-hint" className="sr-only">
          Press Enter to edit. Drag to another column, or press the left or
          right arrow key.
        </p>
        {/* Phones scroll sideways one column at a time; wide screens show all five. */}
        <div className="-mx-4 flex snap-x snap-mandatory scroll-px-4 gap-3 overflow-x-auto px-4 pb-2 lg:mx-0 lg:grid lg:grid-cols-5 lg:overflow-visible lg:px-0">
          {STATUSES.map((status) => {
            const column = shown?.filter((a) => a.status === status.value);
            return (
              <section
                key={status.value}
                aria-labelledby={`column-${status.value}`}
                className="flex w-64 shrink-0 snap-start flex-col gap-2 lg:w-auto"
                onDragOver={(event) => {
                  if (dragged) {
                    event.preventDefault();
                    event.dataTransfer.dropEffect = "move";
                    setOver(status.value);
                  }
                }}
                onDragLeave={(event) => {
                  if (
                    !event.currentTarget.contains(event.relatedTarget as Node)
                  ) {
                    setOver(null);
                  }
                }}
                onDrop={(event) => {
                  event.preventDefault();
                  if (dragged) {
                    move(dragged, status.value);
                  }
                  setDragged(null);
                  setOver(null);
                }}
              >
                <h2
                  id={`column-${status.value}`}
                  className="flex items-center gap-2 px-1 text-sm font-medium"
                >
                  <span
                    aria-hidden
                    className={`size-2 rounded-full ${STATUS_DOTS[status.value]}`}
                  />
                  <span className="flex-1">{status.label}</span>
                  {column && (
                    <span className="text-muted-foreground font-normal tabular-nums">
                      {column.length}
                    </span>
                  )}
                </h2>
                <ul
                  aria-busy={!column}
                  data-over={over === status.value || undefined}
                  className="bg-muted/60 data-over:bg-muted data-over:ring-ring/50 flex min-h-40 flex-1 flex-col gap-2 rounded-xl p-2 transition-colors aria-busy:animate-pulse data-over:ring-2"
                >
                  {column?.length === 0 && (
                    <li className="text-muted-foreground px-2 py-6 text-center text-xs">
                      No applications
                    </li>
                  )}
                  {column?.map((application) => (
                    <li key={application.id}>
                      <div
                        role="button"
                        data-application-id={application.id}
                        tabIndex={0}
                        aria-describedby="move-hint"
                        draggable
                        onDragStart={(event) => {
                          event.dataTransfer.effectAllowed = "move";
                          // Firefox only starts a drag that carries some data.
                          event.dataTransfer.setData(
                            "text/plain",
                            application.id,
                          );
                          setDragged(application);
                        }}
                        onDragEnd={() => {
                          setDragged(null);
                          setOver(null);
                        }}
                        onClick={() => setDialog({ open: true, application })}
                        onKeyDown={(event) => cardKeys(event, application)}
                        className="focus-visible:ring-ring/50 cursor-grab rounded-lg outline-none focus-visible:ring-3 active:cursor-grabbing data-dragging:opacity-50"
                        data-dragging={
                          dragged?.id === application.id || undefined
                        }
                      >
                        <ApplicationCard application={application} />
                      </div>
                    </li>
                  ))}
                </ul>
              </section>
            );
          })}
        </div>
      </div>
      <ApplicationDialog
        open={dialog.open}
        application={dialog.application}
        onOpenChange={(open) => setDialog({ ...dialog, open })}
        savedAction={saved}
      />
    </div>
  );
}
