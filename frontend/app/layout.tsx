import type { Metadata } from "next";

import "./globals.css";

export const metadata: Metadata = {
  title: "Reps Search",
  description:
    "Search your assigned training content and your own practice history.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="flex min-h-full flex-col">{children}</body>
    </html>
  );
}
