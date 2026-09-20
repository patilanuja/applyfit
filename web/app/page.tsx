import Link from "next/link";

import { GuestButton } from "@/components/guest-button";
import { buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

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
    <div className="flex flex-col gap-8">
      <section className="flex flex-col gap-2">
        <h1 className="font-heading text-3xl font-semibold tracking-tight">
          Know how well you fit before you apply
        </h1>
        <p className="text-muted-foreground max-w-2xl">
          ApplyFit tracks your job applications and scores your resume against
          each job description.
        </p>
        <div className="mt-2 flex gap-2">
          <Link href="/signin" className={buttonVariants()}>
            Sign in with GitHub
          </Link>
          <GuestButton />
        </div>
      </section>
      <section className="grid gap-4 sm:grid-cols-3">
        {features.map((feature) => (
          <Card key={feature.title}>
            <CardHeader>
              <CardTitle>{feature.title}</CardTitle>
              <CardDescription>{feature.description}</CardDescription>
            </CardHeader>
          </Card>
        ))}
      </section>
    </div>
  );
}
