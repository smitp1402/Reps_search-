"use client";

import { Plus, Search, Settings } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import type { ReactNode } from "react";

import { setPendingQuestion } from "@/lib/history";
import type { SelectedUser } from "@/lib/session";
import { CARD, FOCUS_RING, INK_BUTTON } from "@/lib/ui";

import { BackButton } from "./BackButton";
import { Logo } from "./Logo";
import { ThemeToggle } from "./ThemeToggle";

interface AppShellProps {
  active: "search" | "settings";
  /** Null when nobody is chosen yet (the settings page can be opened without a user). */
  user: SelectedUser | null;
  /** Titles of the user's Plays. Null while they load or when they could not be loaded. */
  plays: readonly string[] | null;
  history: readonly string[];
  /** The question on screen now, to mark it in the history. */
  currentQuestion?: string;
  /** Asks a question from the history. Without it, the question is handed to the chat page. */
  onAsk?: (question: string) => void;
  /** Clears the chat page. Without it, "New session" is a link to the chat page. */
  onNewQuestion?: () => void;
  children: ReactNode;
}

const NAV = [
  { id: "search", href: "/search", label: "Search", icon: Search },
] as const;

const SECTION_TITLE =
  "text-xs font-semibold uppercase tracking-widest text-muted";

/** The frame of the app pages: the menu on the left, the page on the right. */
export function AppShell({
  active,
  user,
  plays,
  history,
  currentQuestion,
  onAsk,
  onNewQuestion,
  children,
}: AppShellProps) {
  const router = useRouter();
  const newQuestionClass = `${INK_BUTTON} group h-11 w-full justify-start px-4 text-sm`;

  function ask(question: string) {
    if (onAsk) {
      onAsk(question);
    } else if (user) {
      setPendingQuestion(user.id, question);
      router.push("/search");
    }
  }

  return (
    <div className="flex min-h-dvh w-full flex-col gap-4 p-3 sm:p-4 lg:h-dvh lg:flex-row">
      <aside
        className={`${CARD} flex shrink-0 flex-col gap-4 p-4 lg:w-68 lg:overflow-y-auto`}
      >
        <div className="flex items-center justify-between gap-2">
          <Logo />
          <ThemeToggle />
        </div>

        {user &&
          (onNewQuestion ? (
            <button
              type="button"
              onClick={onNewQuestion}
              className={newQuestionClass}
            >
              <Plus
                className="size-4 transition-transform duration-200 group-hover:rotate-90"
                aria-hidden="true"
              />
              New session
            </button>
          ) : (
            <Link href="/search" className={newQuestionClass}>
              <Plus
                className="size-4 transition-transform duration-200 group-hover:rotate-90"
                aria-hidden="true"
              />
              New session
            </Link>
          ))}

        <nav aria-label="Pages" className="flex gap-1 lg:flex-col">
          {NAV.map(({ id, href, label, icon: Icon }) => (
            <Link
              key={id}
              href={user ? href : "/onboarding"}
              aria-current={id === active ? "page" : undefined}
              className={`group flex h-10 flex-1 items-center gap-3 rounded-lg px-3 text-sm font-medium transition-colors duration-150 lg:flex-none ${FOCUS_RING} ${
                id === active
                  ? "bg-primary-soft text-primary"
                  : "text-muted hover:bg-surface-soft hover:text-foreground"
              }`}
            >
              <Icon
                className="size-4 transition-transform duration-200 group-hover:scale-125"
                aria-hidden="true"
              />
              {label}
            </Link>
          ))}
        </nav>

        {plays && plays.length > 0 && (
          <section
            aria-labelledby="shell-plays"
            className="hidden flex-col gap-2 lg:flex"
          >
            <h2 id="shell-plays" className={SECTION_TITLE}>
              My Plays
            </h2>
            <ul className="flex flex-col gap-1.5">
              {plays.map((title) => (
                <li key={title} className="text-sm">
                  {title}
                </li>
              ))}
            </ul>
          </section>
        )}

        {history.length > 0 && (
          <section
            aria-labelledby="shell-history"
            className="hidden min-h-0 flex-col gap-2 lg:flex"
          >
            <h2 id="shell-history" className={SECTION_TITLE}>
              History · this tab
            </h2>
            <ul className="-mx-1 flex flex-col gap-0.5">
              {history.map((question) => (
                <li key={question}>
                  <button
                    type="button"
                    onClick={() => ask(question)}
                    title={`Ask again: ${question}`}
                    className={`w-full truncate rounded-lg px-2.5 py-1.5 text-left text-sm transition-colors duration-150 ${FOCUS_RING} ${
                      question === currentQuestion
                        ? "bg-primary-soft font-medium text-foreground"
                        : "text-muted hover:bg-surface-soft hover:text-foreground"
                    }`}
                  >
                    {question}
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}

        {/* The profile box: who is chosen, and the way to the settings. */}
        <div className="flex items-center gap-2 rounded-xl bg-surface-soft py-2 pl-3 pr-2 lg:mt-auto">
          <div className="flex min-w-0 flex-1 flex-col gap-0.5">
            {user ? (
              <>
                <p className="truncate text-sm font-semibold">
                  {user.displayName}
                </p>
                <p className="truncate text-xs text-muted">
                  <span>{user.companyName} · </span>
                  <Link
                    href="/onboarding"
                    className={`rounded-sm underline underline-offset-2 hover:text-primary hover:no-underline ${FOCUS_RING}`}
                  >
                    Change user
                  </Link>
                </p>
              </>
            ) : (
              <p className="text-sm text-muted">
                Nobody is chosen.{" "}
                <Link
                  href="/onboarding"
                  className={`rounded-sm font-medium text-primary underline underline-offset-2 hover:no-underline ${FOCUS_RING}`}
                >
                  Choose a user
                </Link>
              </p>
            )}
          </div>
          <Link
            href="/settings"
            aria-label="Settings"
            title="Settings"
            aria-current={active === "settings" ? "page" : undefined}
            className={`group inline-flex size-10 shrink-0 items-center justify-center rounded-lg transition-colors duration-150 ${FOCUS_RING} ${
              active === "settings"
                ? "bg-primary-soft text-primary"
                : "text-muted hover:bg-primary-soft hover:text-primary"
            }`}
          >
            <Settings
              className="size-5 transition-transform duration-300 group-hover:rotate-90"
              aria-hidden="true"
            />
          </Link>
        </div>
      </aside>

      <div className="flex min-h-0 min-w-0 flex-1 flex-col gap-2">
        <BackButton />
        {children}
      </div>
    </div>
  );
}
