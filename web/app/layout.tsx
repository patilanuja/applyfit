import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";
import { Geist_Mono, Public_Sans } from "next/font/google";
import { UserMenu } from "@/components/user-menu";
import "./globals.css";

const publicSans = Public_Sans({
  variable: "--font-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "ApplyFit",
  description:
    "Track job applications and see how well your resume fits each one.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${publicSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="flex min-h-full flex-col">
        <header className="border-b">
          <div className="mx-auto flex h-14 w-full max-w-6xl items-center justify-between px-4">
            <Link href="/" className="font-heading text-lg font-[630]">
              ApplyFit
            </Link>
            {/* Reads the session cookie, so it streams in after the static shell. */}
            <Suspense fallback={null}>
              <UserMenu />
            </Suspense>
          </div>
        </header>
        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:py-10">
          {children}
        </main>
      </body>
    </html>
  );
}
