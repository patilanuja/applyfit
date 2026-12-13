"use client";

import { cn } from "cn";
import Link from "next/link";
import {
  startTransition,
  useActionState,
  useOptimistic,
  useRef,
  useState,
  useTransition,
} from "react";

import {
  type SaveResult,
  deleteApplication,
  importJob,
  saveApplication,
} from "@/app/board/actions";
import { AnalyzeButton } from "@/components/analyze-button";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  type Application,
  type FormField,
  STATUSES,
  formatDate,
} from "@/lib/applications";

/** Shows `application`, with a button to edit it; without one, adds a new one. */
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
        {/* The popup unmounts when closed, so each opening starts afresh. */}
        <ApplicationPanel
          application={application}
          savingAction={() => setSaving(true)}
          savedAction={savedAction}
        />
      </DialogContent>
    </Dialog>
  );
}

function ApplicationPanel({
  application,
  savingAction,
  savedAction,
}: {
  application?: Application;
  savingAction: () => void;
  savedAction: () => void;
}) {
  // A saved application opens to read; a click on a card shouldn't risk an edit.
  const [editing, setEditing] = useState(!application);
  if (application && !editing) {
    return (
      <ApplicationView
        application={application}
        editAction={() => setEditing(true)}
      />
    );
  }
  return (
    <>
      <DialogHeader>
        <DialogTitle>
          {application ? "Edit application" : "Add application"}
        </DialogTitle>
      </DialogHeader>
      <ApplicationForm
        application={application}
        savingAction={savingAction}
        savedAction={savedAction}
      />
    </>
  );
}

function ApplicationView({
  application,
  editAction,
}: {
  application: Application;
  editAction: () => void;
}) {
  const details = [
    {
      label: "Status",
      value: STATUSES.find((s) => s.value === application.status)?.label,
    },
    {
      label: "Follow up on",
      value: application.follow_up_on && formatDate(application.follow_up_on),
    },
    {
      label: "Job link",
      wide: true,
      value: application.job_url && (
        <a
          href={application.job_url}
          target="_blank"
          rel="noreferrer"
          className="hover:text-primary block truncate underline underline-offset-3"
        >
          {application.job_url}
        </a>
      ),
    },
    {
      label: "Job description",
      wide: true,
      value: application.job_description && (
        <p className="max-h-48 overflow-y-auto whitespace-pre-wrap">
          {application.job_description}
        </p>
      ),
    },
    {
      label: "Notes",
      wide: true,
      value: application.notes && (
        <p className="max-h-32 overflow-y-auto whitespace-pre-wrap">
          {application.notes}
        </p>
      ),
    },
  ];
  return (
    <>
      <DialogHeader>
        {/* Room on the right for the close button. */}
        <DialogTitle className="pr-8 leading-snug">
          {application.company}
        </DialogTitle>
        <DialogDescription>{application.role}</DialogDescription>
      </DialogHeader>
      <dl className="grid gap-4 sm:grid-cols-2">
        {details.map(
          (detail) =>
            // Only what was filled in.
            detail.value && (
              <div
                key={detail.label}
                className={cn(
                  "flex min-w-0 flex-col gap-1",
                  detail.wide && "sm:col-span-2",
                )}
              >
                <dt className="text-muted-foreground text-xs">
                  {detail.label}
                </dt>
                <dd>{detail.value}</dd>
              </div>
            ),
        )}
      </dl>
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
            Add a job description to analyze your fit.
          </p>
        )}
      </div>
      <DialogFooter>
        <DialogClose render={<Button variant="outline" type="button" />}>
          Close
        </DialogClose>
        <Button type="button" onClick={editAction}>
          Edit
        </Button>
      </DialogFooter>
    </>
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
  const formRef = useRef<HTMLFormElement>(null);
  const [importing, startImporting] = useTransition();
  const [imported, setImported] = useState<{
    ok: boolean;
    message: string;
  } | null>(null);
  const busy = pending || deleting || importing;

  /** Fills the company, role and description from the posting at the job link. */
  function fillFromLink() {
    const input = (name: FormField) =>
      formRef.current!.elements.namedItem(name) as
        HTMLInputElement | HTMLTextAreaElement;
    const url = input("job_url").value.trim();
    if (!url) {
      setImported({ ok: false, message: "Paste the job's link first." });
      return;
    }
    startImporting(async () => {
      const result = await importJob(url);
      if (!result.ok) {
        setImported(result);
        return;
      }
      const missing: string[] = [];
      for (const [name, label] of [
        ["company", "company"],
        ["role", "role"],
        ["job_description", "description"],
      ] as const) {
        const value = result.job[name];
        if (value) {
          // The fields aren't controlled, so they're set as typing would.
          input(name).value = value;
        } else {
          missing.push(label);
        }
      }
      setImported({
        ok: true,
        message:
          missing.length === 0
            ? "Filled in from the posting. Check it before you save."
            : `Filled in what the posting says. It doesn't give the ${missing.join(" or ")}.`,
      });
    });
  }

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
    <form
      ref={formRef}
      action={formAction}
      noValidate
      className="flex flex-col gap-4"
    >
      <div className="flex flex-col gap-2">
        <Label htmlFor="application-job_url">Job link</Label>
        <div className="flex gap-2">
          {/* Focused when Edit swaps the view for the form. */}
          <Input
            {...field("job_url")}
            type="url"
            placeholder="https://"
            maxLength={2048}
            autoFocus
          />
          <Button
            type="button"
            variant="outline"
            disabled={busy}
            onClick={fillFromLink}
          >
            {importing ? "Reading…" : "Fill from link"}
          </Button>
        </div>
        {error("job_url")}
        {imported ? (
          <p
            role={imported.ok ? "status" : "alert"}
            className={cn(
              "text-xs",
              imported.ok ? "text-muted-foreground" : "text-destructive",
            )}
          >
            {imported.message}
          </p>
        ) : (
          <p className="text-muted-foreground text-xs">
            Paste a posting&apos;s link to fill in the company, role and
            description.
          </p>
        )}
      </div>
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
