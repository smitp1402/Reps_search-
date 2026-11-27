"use client";

import { useRouter } from "next/navigation";
import { useCallback } from "react";

import { logOut } from "./session";
import { clearOpenSession, forgetSessions } from "./sessions";

/**
 * "Log out" of this demo. There is no real sign-in, so this forgets the tab's user
 * and their saved sessions, then opens the landing page. Nothing is sent to the server.
 */
export function useLogOut(userId: string | null): () => void {
  const router = useRouter();
  return useCallback(() => {
    if (userId) {
      forgetSessions(userId);
    }
    clearOpenSession();
    logOut();
    router.push("/");
  }, [router, userId]);
}
