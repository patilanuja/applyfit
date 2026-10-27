import { formatDate } from "@/lib/applications";
import { applications, type Stats } from "@/lib/stats";

/** Applications added per week, as bars; hover or focus a bar for its count. */
export function WeeklyChart({ weekly }: { weekly: Stats["weekly"] }) {
  // At least 4, so a quiet stretch doesn't draw full-height bars.
  const top = Math.max(4, ...weekly.map((w) => w.count));
  return (
    <figure className="flex flex-col gap-2">
      <div className="text-muted-foreground relative flex h-48 items-end gap-2 border-b pt-6 text-xs sm:gap-4">
        {/* The top of the scale, as a faint gridline. */}
        <div
          aria-hidden
          className="border-border absolute inset-x-0 top-6 border-t border-dashed"
        />
        <span aria-hidden className="absolute top-0 left-0 tabular-nums">
          {top}
        </span>
        {weekly.map((week) => (
          <div
            key={week.week_start}
            tabIndex={0}
            aria-label={`Week of ${formatDate(week.week_start)}: ${applications(week.count)}`}
            className="group focus-visible:ring-ring/50 relative flex h-full flex-1 items-end justify-center rounded-sm outline-none focus-visible:ring-3"
          >
            <div
              className="bg-primary group-hover:bg-primary/85 w-full max-w-12 rounded-t-[4px]"
              style={{ height: `${(week.count / top) * 100}%` }}
            />
            <span
              role="tooltip"
              className="bg-foreground text-background pointer-events-none absolute mb-1 hidden rounded-md px-2 py-1 whitespace-nowrap group-hover:block group-focus-visible:block"
              style={{ bottom: `${(week.count / top) * 100}%` }}
            >
              {applications(week.count)}
            </span>
          </div>
        ))}
      </div>
      <div
        aria-hidden
        className="text-muted-foreground flex gap-2 text-xs sm:gap-4"
      >
        {weekly.map((week, i) => (
          <span
            key={week.week_start}
            // Every other week on phones, where eight labels don't fit.
            className={`flex-1 text-center whitespace-nowrap tabular-nums ${i % 2 ? "max-sm:invisible" : ""}`}
          >
            {formatDate(week.week_start)}
          </span>
        ))}
      </div>
      <figcaption className="text-muted-foreground text-sm">
        Weeks start on Monday. The last bar is this week so far.
      </figcaption>
    </figure>
  );
}
