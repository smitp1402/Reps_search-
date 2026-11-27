"use client";

import { Settings } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { SearchSession } from "@/components/SearchSession";
import { useSelectedUser } from "@/lib/useSelectedUser";

const BUTTON_CLASS =
  "inline-flex h-9 items-center gap-1.5 rounded-lg border border-border px-3 text-sm font-medium " +
  "transition-colors duration-150 hover:border-primary hover:text-primary " +
  "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary";

export default function SearchPage() {
  const router = useRouter();
  const { ready, user } = useSelectedUser();

  // Nobody selected (for example the address was opened directly): go to the start page.
  useEffect(() => {
    if (ready && !user) {
      router.replace("/");
    }
  }, [ready, user, router]);

  if (!user) {
    return (
      <main className="mx-auto w-full max-w-3xl px-4 py-10 sm:px-6">
        <div
          className="h-6 w-48 animate-pulse rounded-sm bg-border"
          role="status"
          aria-label="Loading"
        />
      </main>
    );
  }

  return (
    <main className="mx-auto flex w-full max-w-3xl flex-col gap-6 px-4 py-8 sm:px-6 sm:py-10">
      <header className="flex flex-col gap-4 border-b border-border pb-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          {/* The start page is the one place where a user is chosen. */}
          <Link
            href="/"
            className="rounded-sm text-sm font-medium text-primary hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
          >
            Reps Search
          </Link>
          <Link href="/settings" className={BUTTON_CLASS}>
            <Settings className="size-4" aria-hidden="true" />
            Settings
          </Link>
        </div>
        <div>
          <h1 className="text-xl font-semibold">{user.displayName}</h1>
          <p className="text-sm text-muted">{user.companyName}</p>
        </div>
      </header>

      {/* A new key per user: the old session, its stream and its answer are thrown away. */}
      <SearchSession key={user.id} user={user} />
    </main>
  );
}
