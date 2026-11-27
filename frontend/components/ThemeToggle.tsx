"use client";

import { Moon, Sun } from "lucide-react";

import { useTheme } from "@/lib/useTheme";

/** One button that switches between light and dark. */
export function ThemeToggle() {
  const { resolved, setChoice } = useTheme();
  const next = resolved === "dark" ? "light" : "dark";
  const Icon = resolved === "dark" ? Sun : Moon;
  return (
    <button
      type="button"
      onClick={() => setChoice(next)}
      aria-label={`Switch to ${next} mode`}
      className="inline-flex size-10 items-center justify-center rounded-full text-foreground transition-colors duration-150 hover:bg-primary-soft hover:text-primary active:opacity-80 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
    >
      <Icon className="size-5" aria-hidden="true" />
    </button>
  );
}
