import type { VariantProps } from "class-variance-authority";
import { AuthError } from "next-auth";
import { redirect } from "next/navigation";

import { signIn } from "@/auth";
import { Button, type buttonVariants } from "@/components/ui/button";

export function GuestButton({
  className,
  size,
  redirectTo = "/",
}: {
  className?: string;
  size?: VariantProps<typeof buttonVariants>["size"];
  /** Where to go once signed in, such as the page that asked for sign-in. */
  redirectTo?: string;
}) {
  return (
    <form
      action={async () => {
        "use server";
        try {
          await signIn("guest", { redirectTo });
        } catch (error) {
          // Fails when the API can't issue a guest token, e.g. while it wakes up.
          if (error instanceof AuthError) {
            const query = new URLSearchParams({
              error: error.type,
              callbackUrl: redirectTo,
            });
            redirect(`/signin?${query}`);
          }
          throw error;
        }
      }}
    >
      <Button type="submit" variant="outline" size={size} className={className}>
        Try as guest
      </Button>
    </form>
  );
}
