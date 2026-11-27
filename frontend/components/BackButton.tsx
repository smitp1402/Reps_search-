"use client";

import { ArrowLeft } from "lucide-react";
import { useRouter } from "next/navigation";

import { FOCUS_RING } from "@/lib/ui";

/** Goes to the page before this one. Opened directly, with nothing before it, it goes to the landing page. */
export function BackButton() {
  const router = useRouter();

  function goBack() {
    if (window.history.length > 1) {
      router.back();
    } else {
      router.push("/");
    }
  }

  return (
    <button
      type="button"
      onClick={goBack}
      className={`group inline-flex h-9 w-fit items-center gap-1.5 rounded-lg px-2.5 text-sm font-medium text-muted transition-colors duration-150 hover:bg-primary-soft hover:text-primary active:opacity-80 ${FOCUS_RING}`}
    >
      <ArrowLeft
        className="size-4 transition-transform duration-200 group-hover:-translate-x-1"
        aria-hidden="true"
      />
      Back
    </button>
  );
}
