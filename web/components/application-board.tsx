import { ApplicationCard } from "@/components/application-card";
import { type Application, STATUSES } from "@/lib/applications";

/** Without `applications`, shows the empty columns while they load. */
export function ApplicationBoard({
  applications,
}: {
  applications?: Application[];
}) {
  return (
    // Phones scroll sideways one column at a time; wide screens show all five.
    <div className="-mx-4 flex snap-x snap-mandatory scroll-px-4 gap-3 overflow-x-auto px-4 pb-2 lg:mx-0 lg:grid lg:grid-cols-5 lg:overflow-visible lg:px-0">
      {STATUSES.map((status) => {
        const column = applications?.filter((a) => a.status === status.value);
        return (
          <section
            key={status.value}
            aria-labelledby={`column-${status.value}`}
            className="flex w-64 shrink-0 snap-start flex-col gap-2 lg:w-auto"
          >
            <h2
              id={`column-${status.value}`}
              className="flex items-baseline justify-between px-1 text-sm font-medium"
            >
              {status.label}
              {column && (
                <span className="text-muted-foreground font-normal tabular-nums">
                  {column.length}
                </span>
              )}
            </h2>
            <ul
              aria-busy={!column}
              className="bg-muted/60 flex min-h-40 flex-1 flex-col gap-2 rounded-xl p-2 aria-busy:animate-pulse"
            >
              {column?.map((application) => (
                <li key={application.id}>
                  <ApplicationCard application={application} />
                </li>
              ))}
            </ul>
          </section>
        );
      })}
    </div>
  );
}
