"use client";

import { cn } from "cn";
import Link from "next/link";
import {
  startTransition,
  useActionState,
  useOptimistic,
  useState,
  useTransition,
} from "react";

import {
  type SaveResult,
  deleteApplication,
  saveApplication,
} from "@/app/board/actions";
import { AnalyzeButton } from "@/components/analyze-button";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { type Application, type FormField, STATUSES } from "@/lib/applications";

/** Edits `application`, or adds a new one without it. */
export function ApplicationDialog({
  open,
  application,
  onOpenChange,
  savedAction,
}: {
  open: boolean;
  application?: Application;
  onOpenChange: (open: boolean) => void;
  savedAction: () => void;
}) {
  // True while a save runs. Closing then would hide its outcome, and a save
  // that's already sent can't be cancelled, so the dialog stays open.
  const [saving, setSaving] = useOptimistic(false);
  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (!saving) {
          onOpenChange(next);
        }
      }}
    >
      <DialogContent className="max-h-[calc(100dvh-2rem)] overflow-y-auto sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>
            {application ? "Edit application" : "Add application"}
          </DialogTitle>
        </DialogHeader>
        {/* The popup unmounts when closed, so each opening starts a fresh form. */}
        <ApplicationForm
          application={application}
          savingAction={() => setSaving(true)}
          savedAction={savedAction}
        />
      </DialogContent>
    </Dialog>
  );
}

function ApplicationForm({
  application,
  savingAction,
  savedAction,
}: {
  application?: Application;
  savingAction: () => void;
  savedAction: () => void;
}) {
  const [failed, formAction, pending] = useActionState(
    async (_previous: SaveResult | null, formData: FormData) => {
      savingAction();
      const result = await saveApplication(application?.id ?? null, formData);
      if (!result.ok) {
        return result;
      }
      // Closes the dialog in the same render that shows the saved card.
      startTransition(savedAction);
      return null;
    },
    null,
  );
  const errors = failed && !failed.ok ? failed.errors : {};
  // Delete asks once more before it deletes.
  const [confirming, setConfirming] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [deleting, startDeleting] = useTransition();
  const busy = pending || deleting;

  function remove(id: string) {
    startDeleting(async () => {
      savingAction();
      const result = await deleteApplication(id);
      if (!result.ok) {
        setDeleteError(result.message);
        setConfirming(false);
        return;
      }
      startTransition(savedAction);
    });
  }

  // React clears the form after every submit, so a failed one shows what was typed.
  function field(name: FormField) {
    const value =
      failed && !failed.ok
        ? failed.values[name]
        : (application?.[name] ?? (name === "status" ? "saved" : ""));
    return {
      id: `application-${name}`,
      name,
      defaultValue: value,
      "aria-invalid": errors[name] ? true : undefined,
      "aria-describedby": errors[name]
        ? `application-${name}-error`
        : undefined,
    };
  }

  function error(name: FormField) {
    return (
      errors[name] && (
        <p
          id={`application-${name}-error`}
          className="text-destructive text-xs"
        >
          {errors[name]}
        </p>
      )
    );
  }

  return (
    // noValidate: the action checks the fields and says what's wrong in words.
    <form action={formAction} noValidate className="flex flex-col gap-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="flex flex-col gap-2">
          <Label htmlFor="application-company">Company</Label>
          <Input {...field("company")} aria-required maxLength={255} />
          {error("company")}
        </div>
        <div className="flex flex-col gap-2">
          <Label htmlFor="application-role">Role</Label>
          <Input {...field("role")} aria-required maxLength={255} />
          {error("role")}
        </div>
        <div className="flex flex-col gap-2">
          <Label htmlFor="application-status">Status</Label>
          <select
            {...field("status")}
            className="border-input focus-visible:border-ring focus-visible:ring-ring/50 dark:bg-input/30 h-8 w-full rounded-lg border bg-transparent px-2 text-base outline-none focus-visible:ring-3 md:text-sm"
          >
            {STATUSES.map((status) => (
              <option key={status.value} value={status.value}>
                {status.label}
              </option>
            ))}
          </select>
          {error("status")}
        </div>
        <div className="flex flex-col gap-2">
          <Label htmlFor="application-follow_up_on">Follow up on</Label>
          <Input {...field("follow_up_on")} type="date" />
          {error("follow_up_on")}
        </div>
      </div>
      <div className="flex flex-col gap-2">
        <Label htmlFor="application-job_url">Job link</Label>
        <Input
          {...field("job_url")}
          type="url"
          placeholder="https://"
          maxLength={2048}
        />
        {error("job_url")}
      </div>
      <div className="flex flex-col gap-2">
        <Label htmlFor="application-job_description">Job description</Label>
        <Textarea
          {...field("job_description")}
          maxLength={12_000}
          className="max-h-48"
        />
        {error("job_description")}
      </div>
      <div className="flex flex-col gap-2">
        <Label htmlFor="application-notes">Notes</Label>
        <Textarea {...field("notes")} maxLength={10_000} className="max-h-32" />
        {error("notes")}
      </div>
      {application && (
        <div className="flex flex-col gap-2 border-t pt-4">
          <h3 className="text-sm font-medium">Fit analysis</h3>
          {application.fit ? (
            <>
              <p className="text-muted-foreground text-sm">
                Your resume was scored against the saved job description.
              </p>
              <Link
                href={`/analyses/${application.fit.analysis_id}`}
                // cn: buttonVariants alone keeps the base border-transparent.
                className={cn(buttonVariants({ variant: "outline" }), "w-fit")}
              >
                <span className="tabular-nums">
                  Fit {application.fit.score}/100
                </span>
                <span className="text-muted-foreground font-normal">
                  View details
                </span>
              </Link>
            </>
          ) : application.job_description ? (
            <>
              <p className="text-muted-foreground text-sm">
                Scores your resume against the saved job description.
              </p>
              <AnalyzeButton
                applicationId={application.id}
                label="Analyze fit"
                variant="outline"
              />
            </>
          ) : (
            <p className="text-muted-foreground text-sm">
              Add a job description and save it to analyze your fit.
            </p>
          )}
        </div>
      )}
      {failed && !failed.ok && (
        <p role="alert" className="text-destructive text-sm">
          {failed.message}
        </p>
      )}
      {deleteError && (
        <p role="alert" className="text-destructive text-sm">
          {deleteError}
        </p>
      )}
      <DialogFooter>
        {application && (
          <Button
            type="button"
            variant="destructive"
            disabled={busy}
            onClick={() =>
              confirming ? remove(application.id) : setConfirming(true)
            }
            className="sm:mr-auto"
          >
            {deleting ? "Deleting…" : confirming ? "Delete for good" : "Delete"}
          </Button>
        )}
        <DialogClose
          render={<Button variant="outline" type="button" disabled={busy} />}
        >
          Cancel
        </DialogClose>
        <Button type="submit" disabled={busy}>
          {pending ? "Saving…" : "Save"}
        </Button>
      </DialogFooter>
    </form>
  );
}
