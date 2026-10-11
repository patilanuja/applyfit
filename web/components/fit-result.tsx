import type { Analysis } from "@/lib/analyses";

function Heading({
  id,
  children,
  count,
}: {
  id: string;
  children: string;
  count?: number;
}) {
  return (
    <h2 id={id} className="flex items-baseline gap-2 text-lg font-[630]">
      {children}
      {count !== undefined && (
        <span className="text-muted-foreground text-base font-normal tabular-nums">
          {count}
        </span>
      )}
    </h2>
  );
}

/** How the result was made: by which model, or copied from an earlier run. */
function source(analysis: Analysis): string {
  // The API copies a cached result with no time spent on it.
  if (analysis.latency_ms === 0) {
    return "Reused from an earlier analysis of this resume and job description.";
  }
  const seconds = Math.round((analysis.latency_ms ?? 0) / 1000);
  // Non-breaking spaces keep "in 93 s." together on one line.
  return `Scored by ${analysis.model} in\u00a0${seconds}\u00a0s.`;
}

/** A finished analysis: score, gaps, matches with their evidence, bullets. */
export function FitResult({ analysis }: { analysis: Analysis }) {
  const score = analysis.score ?? 0;
  const matched = analysis.matched_skills ?? [];
  const missing = analysis.missing_skills ?? [];
  const bullets = analysis.suggested_bullets ?? [];

  return (
    <div className="flex flex-col gap-10">
      <div className="grid gap-8 sm:grid-cols-2 sm:gap-10">
        <section aria-labelledby="fit-score" className="flex flex-col gap-3">
          <h2 id="fit-score" className="sr-only">
            Score
          </h2>
          <p className="font-heading text-6xl font-[630] tracking-tight tabular-nums">
            {score}
            <span className="text-muted-foreground text-2xl font-normal">
              /100
            </span>
          </p>
          <div
            aria-hidden
            className="bg-muted h-2 overflow-hidden rounded-full"
          >
            <div
              className="bg-primary h-full rounded-full"
              style={{ width: `${score}%` }}
            />
          </div>
          <p className="text-muted-foreground text-sm text-pretty">
            Must-have skills count for up to 60 points, nice-to-haves for 20 and
            seniority for 20. {source(analysis)}
          </p>
        </section>
        <section aria-labelledby="fit-missing" className="flex flex-col gap-3">
          <Heading id="fit-missing" count={missing.length}>
            Missing
          </Heading>
          {missing.length > 0 ? (
            <ul className="flex list-disc flex-col gap-1 pl-5">
              {missing.map((skill) => (
                <li key={skill}>{skill}</li>
              ))}
            </ul>
          ) : (
            <p className="text-muted-foreground">
              Nothing. The resume shows every requirement found.
            </p>
          )}
        </section>
      </div>

      <section aria-labelledby="fit-matched" className="flex flex-col gap-3">
        <Heading id="fit-matched" count={matched.length}>
          Matched, with evidence
        </Heading>
        {matched.length > 0 ? (
          <ul className="flex flex-col divide-y">
            {matched.map((match) => (
              <li
                key={`${match.skill}:${match.evidence}`}
                className="flex flex-col gap-1.5 py-3 first:pt-0"
              >
                <p className="font-medium">{match.skill}</p>
                <blockquote className="text-muted-foreground border-l-2 pl-3 text-sm whitespace-pre-line">
                  {match.evidence}
                </blockquote>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-muted-foreground">
            The resume shows none of the requirements found.
          </p>
        )}
      </section>

      <section aria-labelledby="fit-bullets" className="flex flex-col gap-3">
        <Heading id="fit-bullets">Suggested resume bullets</Heading>
        <p className="text-muted-foreground text-sm">
          Your experience, reworded for this job by a language model. Check each
          one against what you did before you use it.
        </p>
        <ol className="flex list-decimal flex-col gap-3 pl-5 marker:tabular-nums">
          {bullets.map((bullet) => (
            <li key={bullet} className="pl-1 text-pretty">
              {bullet}
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}
