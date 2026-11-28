import {
  BookOpen,
  DatabaseZap,
  FileCheck2,
  Lock,
  Mic,
  Play,
  ShieldCheck,
  TextQuote,
} from "lucide-react";
import Link from "next/link";

import { Logo } from "@/components/Logo";
import { OrbWave } from "@/components/Orb";
import { ProductPreview } from "@/components/ProductPreview";
import { StartLink } from "@/components/StartLink";
import { ThemeToggle } from "@/components/ThemeToggle";
import { CARD, FOCUS_RING, INK_BUTTON } from "@/lib/ui";

// An icon in a tinted square. It turns solid and tilts when its card is hovered.
const ICON_CHIP =
  "inline-flex size-11 items-center justify-center rounded-xl bg-primary-soft text-primary transition duration-200 group-hover:-rotate-6 group-hover:scale-110 group-hover:bg-primary group-hover:text-primary-foreground";

const NAV_LINK = `rounded-sm text-sm font-medium text-muted transition-colors duration-150 hover:text-foreground ${FOCUS_RING}`;

const SECTIONS = [
  { href: "#how-it-works", label: "How it works" },
  { href: "#what-it-searches", label: "What it searches" },
  { href: "#safety", label: "Safety" },
] as const;

const SEARCHES = [
  {
    icon: BookOpen,
    title: "Your assigned training",
    text: "Documents, videos and images of the Plays assigned to you.",
  },
  {
    icon: Mic,
    title: "Your own practice",
    text: "What you said in your pitches, your scores and your coach's feedback.",
  },
  {
    icon: Lock,
    title: "Nothing else",
    text: "No other company, no unassigned content, no colleague's work.",
  },
] as const;

const STEPS = [
  {
    title: "Ask",
    text: "Type a question in your own words. Typos are fine.",
  },
  {
    title: "Search",
    text: "Only your allowed content is searched. Access is checked on every question.",
  },
  {
    title: "Answer",
    text: "A short answer with its source — or an honest “not found”. It does not guess.",
  },
] as const;

const SAFETY = [
  {
    icon: DatabaseZap,
    title: "Access is decided by the database",
    text: "Who you are comes from the system, never from the question or from the AI model.",
  },
  {
    icon: TextQuote,
    title: "Refusals use fixed words",
    text: "Out-of-scope questions and missing facts get one fixed sentence. Nothing is made up.",
  },
  {
    icon: FileCheck2,
    title: "Numbers and sources are checked",
    text: "A number that is not in the source, or a source that was not found, blocks the answer.",
  },
] as const;

/** The front page. It only explains the product; "Start searching" leads to onboarding. */
export default function LandingPage() {
  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-20 px-4 pb-10 sm:px-8 lg:gap-24">
      <header className="flex h-20 items-center justify-between gap-4">
        <Logo />
        <nav
          aria-label="Sections"
          className="hidden items-center gap-8 md:flex"
        >
          {SECTIONS.map(({ href, label }) => (
            <a key={href} href={href} className={NAV_LINK}>
              {label}
            </a>
          ))}
        </nav>
        <div className="flex items-center gap-2">
          <ThemeToggle />
          <StartLink
            className={`${INK_BUTTON} h-11 rounded-full px-5 text-sm`}
            withArrow={false}
          />
        </div>
      </header>

      <main className="flex flex-col gap-20 lg:gap-24">
        <section className="grid items-center gap-8 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
          <div className="flex flex-col items-start gap-6">
            <p className="inline-flex items-center gap-2 rounded-full border border-border bg-surface px-3 py-1 text-xs font-medium">
              <ShieldCheck className="size-4 text-primary" aria-hidden="true" />
              Answers only from what you are allowed to see
            </p>
            <h1 className="text-4xl font-bold leading-[1.05] tracking-tight sm:text-6xl lg:text-7xl">
              Answers from your own training. With the source.
            </h1>
            <p className="max-w-xl text-lg leading-8 text-muted">
              Ask a question in plain words. Reps Search answers only from the
              content you are allowed to see, and shows exactly where it found
              it.
            </p>
            <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
              <StartLink />
              <a
                href="#how-it-works"
                className={`group inline-flex h-12 items-center gap-2 rounded-sm text-base font-semibold transition-colors duration-150 hover:text-primary ${FOCUS_RING}`}
              >
                <Play
                  className="size-4 transition-transform duration-200 group-hover:scale-125"
                  aria-hidden="true"
                />
                See how it works
              </a>
            </div>
          </div>
          <div className="hidden justify-center lg:flex">
            <OrbWave className="w-[30rem] max-w-full" />
          </div>
        </section>

        <section aria-label="Example questions and answers">
          <ProductPreview />
        </section>

        <section
          id="what-it-searches"
          aria-labelledby="what-it-searches-title"
          className="flex scroll-mt-8 flex-col gap-8"
        >
          <h2
            id="what-it-searches-title"
            className="text-3xl font-bold tracking-tight sm:text-4xl"
          >
            What it searches
          </h2>
          <ul className="grid gap-5 md:grid-cols-3">
            {SEARCHES.map(({ icon: Icon, title, text }) => (
              <li
                key={title}
                className={`${CARD} group flex flex-col gap-2 p-7 transition duration-200 hover:-translate-y-1 hover:border-primary`}
              >
                <span className={`mb-2 ${ICON_CHIP}`}>
                  <Icon className="size-5" aria-hidden="true" />
                </span>
                <h3 className="text-xl font-semibold">{title}</h3>
                <p className="text-sm leading-6 text-muted">{text}</p>
              </li>
            ))}
          </ul>
        </section>

        <section
          id="how-it-works"
          aria-labelledby="how-it-works-title"
          className="flex scroll-mt-8 flex-col gap-8"
        >
          <h2
            id="how-it-works-title"
            className="text-3xl font-bold tracking-tight sm:text-4xl"
          >
            How it works
          </h2>
          <ol className="grid gap-8 md:grid-cols-3">
            {STEPS.map(({ title, text }, position) => (
              <li key={title} className="flex flex-col gap-2">
                <span className="text-sm font-semibold text-primary">
                  {String(position + 1).padStart(2, "0")}
                </span>
                <h3 className="text-2xl font-semibold">{title}</h3>
                <p className="text-sm leading-6 text-muted">{text}</p>
              </li>
            ))}
          </ol>
        </section>

        <section
          id="safety"
          aria-labelledby="safety-title"
          className="flex scroll-mt-8 flex-col gap-8"
        >
          <h2
            id="safety-title"
            className="text-3xl font-bold tracking-tight sm:text-4xl"
          >
            Safety
          </h2>
          <ul className="grid gap-8 md:grid-cols-3">
            {SAFETY.map(({ icon: Icon, title, text }) => (
              <li key={title} className="group flex flex-col gap-2">
                <span className={`mb-1 ${ICON_CHIP}`}>
                  <Icon className="size-5" aria-hidden="true" />
                </span>
                <h3 className="text-lg font-semibold">{title}</h3>
                <p className="text-sm leading-6 text-muted">{text}</p>
              </li>
            ))}
          </ul>
        </section>

        {/* A dark box in both themes: navy in light mode, near-black in dark mode. */}
        <section
          aria-labelledby="start-title"
          className="flex flex-col items-start justify-between gap-6 rounded-2xl border border-feature-border bg-dark-box p-8 text-white sm:p-14 md:flex-row md:items-center"
        >
          <div className="flex flex-col gap-2">
            <h2
              id="start-title"
              className="text-3xl font-bold tracking-tight sm:text-5xl"
            >
              Ask your first question.
            </h2>
            <p className="text-base text-white/75">
              If the answer is not in your materials, Reps Search says so.
            </p>
          </div>
          <StartLink className="inline-flex h-14 shrink-0 items-center justify-center gap-2 rounded-lg bg-white px-7 text-base font-semibold text-[#0b1b3a] group transition duration-150 hover:opacity-90 active:opacity-80 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white" />
        </section>
      </main>

      <footer className="flex flex-wrap items-center justify-between gap-4 text-sm">
        <p className="font-semibold">Reps Search</p>
        <nav aria-label="Footer" className="flex flex-wrap items-center gap-6">
          {SECTIONS.map(({ href, label }) => (
            <a key={href} href={href} className={NAV_LINK}>
              {label}
            </a>
          ))}
          <Link href="/settings" className={NAV_LINK}>
            Settings
          </Link>
        </nav>
      </footer>
    </div>
  );
}
