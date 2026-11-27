"use client";

import { ArrowRight, Check, Search } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { BackButton } from "@/components/BackButton";
import { LoadError, SkeletonRows } from "@/components/LoadStates";
import { Logo } from "@/components/Logo";
import { ThemeToggle } from "@/components/ThemeToggle";
import { getCompanies, getMe, getUsers } from "@/lib/api";
import { setPendingQuestion } from "@/lib/history";
import { filterPeople } from "@/lib/people";
import { saveSelectedUser } from "@/lib/session";
import { starterQuestions } from "@/lib/starters";
import type { Company, UserItem } from "@/lib/types";
import {
  CARD,
  FIELD,
  FOCUS_RING,
  INK_BUTTON,
  OUTLINE_BUTTON,
  PRIMARY_BUTTON,
} from "@/lib/ui";
import { useLoad } from "@/lib/useLoad";

type Step = 1 | 2 | 3;

const OPTION =
  `flex w-full items-center justify-between gap-3 rounded-lg border px-4 py-3 text-left ` +
  `transition-colors duration-150 ${FOCUS_RING}`;
const OPTION_IDLE = "border-border bg-surface hover:border-primary";
const OPTION_CHOSEN = "border-primary bg-primary-soft font-semibold";

function plural(count: number, word: string): string {
  return `${count} ${word}${count === 1 ? "" : "s"}`;
}

function StepHeader({ step, title }: { step: Step; title: string }) {
  return (
    <div className="flex flex-col gap-3">
      <p className="text-xs font-semibold uppercase tracking-widest text-primary">
        Step {step} of 3
      </p>
      <h1
        tabIndex={-1}
        data-step-title
        className="rounded-sm text-2xl font-bold tracking-tight outline-none sm:text-3xl"
      >
        {title}
      </h1>
    </div>
  );
}

export default function OnboardingPage() {
  const router = useRouter();
  const [step, setStep] = useState<Step>(1);
  const [company, setCompany] = useState<Company | null>(null);
  const [person, setPerson] = useState<UserItem | null>(null);
  const [typed, setTyped] = useState("");

  const companies = useLoad("companies", getCompanies);
  const people = useLoad(company ? company.id : null, (signal) =>
    getUsers(company?.id ?? "", signal),
  );
  const me = useLoad(step === 3 && person ? person.id : null, (signal) =>
    getMe(person?.id ?? "", signal),
  );

  // The card is rebuilt for each step. Without this, keyboard focus would fall back to the
  // top of the page; it goes to the new title instead. Not on the first step of a fresh page.
  const cardRef = useRef<HTMLDivElement | null>(null);
  const firstRender = useRef(true);
  useEffect(() => {
    if (firstRender.current) {
      firstRender.current = false;
      return;
    }
    cardRef.current?.querySelector<HTMLElement>("[data-step-title]")?.focus();
  }, [step]);

  function chooseCompany(next: Company) {
    setCompany(next);
    // A person belongs to one company: a new company clears the old choice.
    if (next.id !== company?.id) {
      setPerson(null);
      setTyped("");
    }
  }

  /** The user is saved only here, at the very end. Leaving earlier changes nothing. */
  function start(question?: string) {
    if (!company || !person) {
      return;
    }
    saveSelectedUser({
      id: person.id,
      displayName: person.display_name,
      companyId: company.id,
      companyName: company.name,
    });
    if (question) {
      setPendingQuestion(person.id, question);
    }
    router.push("/search");
  }

  const allPeople = people.state.status === "ready" ? people.state.data : [];
  const shownPeople = filterPeople(allPeople, typed);

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-1 flex-col px-4 pb-10 sm:px-8">
      <header className="flex h-20 items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <BackButton />
          <Logo />
        </div>
        <ThemeToggle />
      </header>

      <main className="flex flex-1 items-start justify-center pt-4 sm:pt-10">
        <div
          key={step}
          ref={cardRef}
          className={`${CARD} flex w-full max-w-md animate-fade-up flex-col gap-5 p-6 sm:p-7`}
        >
          {step === 1 && (
            <>
              <StepHeader step={1} title="Choose your company" />
              <p className="text-sm leading-6 text-muted">
                This demo has no login. Your choice decides what the search may
                see.
              </p>
              {companies.state.status === "loading" && (
                <SkeletonRows label="Loading companies" rows={5} />
              )}
              {companies.state.status === "error" && (
                <LoadError
                  message={companies.state.message}
                  onRetry={companies.retry}
                />
              )}
              {companies.state.status === "ready" &&
                (companies.state.data.length === 0 ? (
                  <p className="text-sm text-muted">
                    No company is loaded yet. Run the data loader first.
                  </p>
                ) : (
                  <ul className="flex flex-col gap-2.5" aria-label="Companies">
                    {companies.state.data.map((item) => {
                      const chosen = item.id === company?.id;
                      return (
                        <li key={item.id}>
                          <button
                            type="button"
                            aria-pressed={chosen}
                            onClick={() => chooseCompany(item)}
                            className={`${OPTION} ${chosen ? OPTION_CHOSEN : OPTION_IDLE}`}
                          >
                            {item.name}
                            {chosen && (
                              <Check
                                className="size-5 shrink-0 text-primary"
                                aria-hidden="true"
                              />
                            )}
                          </button>
                        </li>
                      );
                    })}
                  </ul>
                ))}
              <button
                type="button"
                disabled={!company}
                onClick={() => setStep(2)}
                className={`${INK_BUTTON} h-12 text-base`}
              >
                Continue
              </button>
            </>
          )}

          {step === 2 && company && (
            <>
              <StepHeader step={2} title="Choose who you are" />
              <div className="relative">
                <Search
                  className="pointer-events-none absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-muted"
                  aria-hidden="true"
                />
                <input
                  type="search"
                  value={typed}
                  onChange={(event) => setTyped(event.target.value)}
                  placeholder="Find a person"
                  aria-label="Find a person"
                  autoComplete="off"
                  className={`${FIELD} pl-10`}
                />
              </div>
              {people.state.status === "loading" && (
                <SkeletonRows label="Loading people" rows={4} height="h-14" />
              )}
              {people.state.status === "error" && (
                <LoadError
                  message={people.state.message}
                  onRetry={people.retry}
                />
              )}
              {people.state.status === "ready" && (
                <>
                  {shownPeople.length > 0 && (
                    <ul
                      className="-mx-1 flex max-h-72 flex-col gap-2.5 overflow-y-auto px-1 py-1"
                      aria-label="People"
                    >
                      {shownPeople.map((item) => {
                        const chosen = item.id === person?.id;
                        return (
                          <li key={item.id}>
                            <button
                              type="button"
                              aria-pressed={chosen}
                              onClick={() => setPerson(item)}
                              className={`${OPTION} ${chosen ? OPTION_CHOSEN : OPTION_IDLE}`}
                            >
                              <span className="flex min-w-0 flex-col">
                                <span className="truncate">
                                  {item.display_name}
                                </span>
                                <span className="truncate text-xs font-normal text-muted">
                                  {item.username}
                                </span>
                              </span>
                              {chosen && (
                                <Check
                                  className="size-5 shrink-0 text-primary"
                                  aria-hidden="true"
                                />
                              )}
                            </button>
                          </li>
                        );
                      })}
                    </ul>
                  )}
                  <p className="text-xs text-muted" aria-live="polite">
                    {allPeople.length === 0
                      ? `${company.name} has no active people.`
                      : shownPeople.length === 0
                        ? `Nobody in ${company.name} matches “${typed.trim()}”.`
                        : `${allPeople.length} active ${allPeople.length === 1 ? "person" : "people"} in ${company.name}`}
                  </p>
                </>
              )}
              <div className="flex gap-2.5">
                <button
                  type="button"
                  onClick={() => setStep(1)}
                  className={`${OUTLINE_BUTTON} h-12 px-5 text-base`}
                >
                  Back
                </button>
                <button
                  type="button"
                  disabled={!person}
                  onClick={() => setStep(3)}
                  className={`${INK_BUTTON} h-12 flex-1 text-base`}
                >
                  Continue
                </button>
              </div>
            </>
          )}

          {step === 3 && company && person && (
            <>
              <StepHeader step={3} title="You are set" />
              <div className="flex flex-col gap-2 rounded-xl bg-surface-soft p-4">
                <p className="font-semibold">
                  {person.display_name} · {company.name}
                </p>
                {me.state.status === "loading" && (
                  <SkeletonRows
                    label="Loading your summary"
                    rows={2}
                    height="h-4"
                  />
                )}
                {me.state.status === "error" && (
                  <LoadError message={me.state.message} onRetry={me.retry} />
                )}
                {me.state.status === "ready" && (
                  <>
                    <p className="text-sm text-muted">
                      {me.state.data.plays.length === 0
                        ? "No assigned Plays. Only your own practice is searched."
                        : `${plural(me.state.data.plays.length, "assigned Play")}: ${me.state.data.plays.join(", ")}`}
                    </p>
                    <p className="text-sm text-muted">
                      {me.state.data.submissions === 0
                        ? "No practice submissions yet"
                        : plural(
                            me.state.data.submissions,
                            "practice submission",
                          )}
                    </p>
                  </>
                )}
              </div>
              {me.state.status === "ready" && (
                <div className="flex flex-col gap-2.5">
                  <h2 className="text-xs font-semibold uppercase tracking-widest text-muted">
                    Try asking
                  </h2>
                  <ul className="flex flex-col gap-2.5">
                    {starterQuestions(me.state.data).map((question) => (
                      <li key={question}>
                        <button
                          type="button"
                          onClick={() => start(question)}
                          className={`${OPTION} ${OPTION_IDLE} hover:text-primary`}
                        >
                          {question}
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              <div className="flex gap-2.5">
                <button
                  type="button"
                  onClick={() => setStep(2)}
                  className={`${OUTLINE_BUTTON} h-12 px-5 text-base`}
                >
                  Back
                </button>
                <button
                  type="button"
                  onClick={() => start()}
                  className={`${PRIMARY_BUTTON} h-12 flex-1 text-base`}
                >
                  Start searching
                  <ArrowRight className="size-4" aria-hidden="true" />
                </button>
              </div>
            </>
          )}
        </div>
      </main>
    </div>
  );
}
