import type { VariantProps } from "class-variance-authority";
import { AuthError } from "next-auth";
import { redirect } from "next/navigation";

import { signIn } from "@/auth";
import { Button, type buttonVariants } from "@/components/ui/button";

export function GuestButton({
  className,
  size,
}: {
  className?: string;
  size?: VariantProps<typeof buttonVariants>["size"];
}) {
  return (
    <form
      action={async () => {
        "use server";
        try {
          await signIn("guest", { redirectTo: "/" });
        } catch (error) {
          // Fails when the API can't issue a guest token, e.g. while it wakes up.
          if (error instanceof AuthError) {
            redirect(`/signin?error=${error.type}`);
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
