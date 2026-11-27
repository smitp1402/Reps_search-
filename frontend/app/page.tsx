"use client";

import {
  ArrowRight,
  FileText,
  Lock,
  MessageSquareText,
  Settings,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { UserPicker } from "@/components/UserPicker";
import { saveSelectedUser, type SelectedUser } from "@/lib/session";

const POINTS = [
  {
    icon: FileText,
    title: "Your assigned training content",
    text: "Documents, videos and images of the Plays assigned to you.",
  },
  {
    icon: MessageSquareText,
    title: "Your own practice history",
    text: "What you said in your pitches, your scores and your coach's feedback.",
  },
  {
    icon: Lock,
    title: "Nothing else",
    text: "No other company, no unassigned Play, no colleague's submissions.",
  },
] as const;

export default function LandingPage() {
  const router = useRouter();
  const [user, setUser] = useState<SelectedUser | null>(null);

  function start() {
    if (!user) {
      return;
    }
    saveSelectedUser(user);
    router.push("/search");
  }

  return (
    <main className="mx-auto flex w-full max-w-4xl flex-col gap-10 px-4 py-10 sm:px-6 sm:py-16">
      <header className="flex flex-col gap-3">
        <div className="flex items-center justify-between gap-3">
          <p className="text-sm font-medium text-primary">Reps Search</p>
          <Link
            href="/settings"
            className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-border px-3 text-sm font-medium transition-colors duration-150 hover:border-primary hover:text-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
          >
            <Settings className="size-4" aria-hidden="true" />
            Settings
          </Link>
        </div>
        <h1 className="max-w-2xl text-3xl font-semibold tracking-tight sm:text-4xl">
          Ask a question. Get an answer from your own materials, with the
          source.
        </h1>
        <p className="max-w-2xl text-base text-muted">
          Every answer comes from content you are allowed to see and shows where
          it was found.
        </p>
      </header>

      <ul className="grid gap-4 sm:grid-cols-3">
        {POINTS.map(({ icon: Icon, title, text }) => (
          <li
            key={title}
            className="flex flex-col gap-2 border-l-2 border-border pl-4"
          >
            <Icon className="size-5 text-primary" aria-hidden="true" />
            <p className="text-sm font-medium">{title}</p>
            <p className="text-sm text-muted">{text}</p>
          </li>
        ))}
      </ul>

      <section
        aria-labelledby="choose-user"
        className="flex flex-col gap-5 rounded-xl border border-border bg-surface p-5 sm:p-6"
      >
        <div className="flex flex-col gap-1">
          <h2 id="choose-user" className="text-lg font-semibold">
            Who is searching?
          </h2>
          <p className="text-sm text-muted">
            This demo has no login. Choosing a user decides what the search may
            see.
          </p>
        </div>
        <UserPicker onChange={setUser} />
        <div>
          <button
            type="button"
            onClick={start}
            disabled={!user}
            className="inline-flex h-11 items-center gap-2 rounded-lg bg-primary px-5 text-base font-medium text-primary-foreground transition-opacity duration-150 hover:opacity-90 active:opacity-80 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary disabled:cursor-not-allowed disabled:opacity-40"
          >
            Start searching
            <ArrowRight className="size-4" aria-hidden="true" />
          </button>
        </div>
      </section>
    </main>
  );
}
