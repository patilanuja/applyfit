import { CalendarClock, Gauge } from "lucide-react";

import { type Application, formatDate } from "@/lib/applications";

export function ApplicationCard({ application }: { application: Application }) {
  return (
    <article className="bg-card text-card-foreground ring-foreground/10 hover:ring-foreground/25 flex flex-col gap-1 rounded-lg p-3 text-sm shadow-xs ring-1 transition-shadow hover:shadow-sm">
      <h3 className="truncate font-medium">{application.company}</h3>
      <p className="text-muted-foreground line-clamp-2">{application.role}</p>
      {application.fit && (
        <p className="text-muted-foreground mt-1 flex items-center gap-1.5 text-xs">
          <Gauge className="size-3.5" aria-hidden />
          <span className="tabular-nums">Fit {application.fit.score}/100</span>
        </p>
      )}
      {application.follow_up_on && (
        <p className="text-muted-foreground mt-1 flex items-center gap-1.5 text-xs">
          <CalendarClock className="size-3.5" aria-hidden />
          Follow up {formatDate(application.follow_up_on)}
        </p>
      )}
    </article>
  );
}
