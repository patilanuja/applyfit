import { Suspense } from "react";

import { SignInActions } from "@/components/sign-in-actions";

const features = [
  {
    title: "Fit analysis",
    description:
      "Paste a job description and get a 0–100 fit score with matched and missing skills.",
  },
  {
    title: "Application board",
    description:
      "Move every application from Saved to Applied, Interview, Offer or Rejected.",
  },
  {
    title: "Follow-ups and stats",
    description:
      "See what's due today, your response rate and your average fit score.",
  },
];

export default function Home() {
  return (
    <div className="flex flex-col gap-14 sm:gap-20">
      <section className="flex max-w-3xl flex-col gap-4 pt-4 sm:pt-10">
        <h1 className="font-heading text-4xl leading-[1.08] font-[630] tracking-tight text-balance sm:text-6xl">
          Know how well you fit before you apply
        </h1>
        <p className="text-muted-foreground max-w-xl text-lg text-pretty">
          ApplyFit tracks your job applications and scores your resume against
          each job description.
        </p>
        {/* Reads the session cookie, so it streams in after the static shell. */}
        <Suspense fallback={null}>
          <SignInActions />
        </Suspense>
      </section>
      <dl className="grid gap-8 sm:grid-cols-3 sm:gap-10">
        {features.map((feature) => (
          <div key={feature.title} className="flex flex-col gap-1.5">
            <dt className="font-[630]">{feature.title}</dt>
            <dd className="text-muted-foreground text-pretty">
              {feature.description}
            </dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
