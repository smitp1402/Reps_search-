"use client";

import { THEME_CHOICES, type ThemeChoice } from "@/lib/theme";
import { CARD, FOCUS_RING } from "@/lib/ui";
import { useTheme } from "@/lib/useTheme";

const LABELS: Record<ThemeChoice, string> = {
  light: "Light",
  dark: "Dark",
  system: "System",
};

/** Light, dark, or the same as the computer. Kept in this browser. */
export function AppearanceCard() {
  const { choice, setChoice } = useTheme();
  return (
    <section
      aria-labelledby="appearance-title"
      className={`${CARD} flex flex-col gap-4 p-6`}
    >
      <h2 id="appearance-title" className="text-lg font-semibold">
        Appearance
      </h2>
      <div
        role="group"
        aria-labelledby="appearance-title"
        className="grid grid-cols-3 gap-1 rounded-lg bg-surface-soft p-1"
      >
        {THEME_CHOICES.map((item) => (
          <button
            key={item}
            type="button"
            aria-pressed={item === choice}
            onClick={() => setChoice(item)}
            className={`h-9 rounded-sm text-sm font-medium transition-colors duration-150 ${FOCUS_RING} ${
              item === choice
                ? "border border-border bg-surface text-foreground"
                : "text-muted hover:text-foreground"
            }`}
          >
            {LABELS[item]}
          </button>
        ))}
      </div>
    </section>
  );
}
