import type { Metadata } from "next";

import { THEME_INIT_SCRIPT } from "@/lib/theme";

import "./globals.css";

export const metadata: Metadata = {
  title: "Reps Search",
  description:
    "Search your assigned training content and your own practice history.",
};

/** The outer frame of every page: global styles and the theme, set before the first draw. */
export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    // The script below sets data-theme before React starts, so the tag differs on purpose.
    <html lang="en" className="h-full antialiased" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
      </head>
      <body className="flex min-h-full flex-col">{children}</body>
    </html>
  );
}
