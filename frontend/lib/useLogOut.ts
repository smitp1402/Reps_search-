"use client";

import { useRouter } from "next/navigation";
import { useCallback } from "react";

import { forgetHistory } from "./history";
import { logOut } from "./session";
import { clearThread } from "./thread";

/**
 * "Log out" of this demo. There is no real sign-in, so this forgets the tab's user,
 * question list and answers, then opens the landing page. Nothing is sent to the server.
 */
export function useLogOut(userId: string | null): () => void {
  const router = useRouter();
  return useCallback(() => {
    if (userId) {
      forgetHistory(userId);
    }
    clearThread();
    logOut();
    router.push("/");
  }, [router, userId]);
}
