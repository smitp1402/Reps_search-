"use client";

import { LogOut } from "lucide-react";
import Link from "next/link";

import { initials } from "@/lib/people";
import type { SelectedUser } from "@/lib/session";
import type { Me } from "@/lib/types";
import { CARD, OUTLINE_BUTTON } from "@/lib/ui";
import type { Loadable } from "@/lib/useLoad";
import { useLogOut } from "@/lib/useLogOut";

import { LoadError, SkeletonRows } from "./LoadStates";

interface ProfileCardProps {
  /** Null when nobody is chosen yet. */
  user: SelectedUser | null;
  me: Loadable<Me>;
  onRetry: () => void;
}

const LABEL = "text-muted";

/** Who is using the app: name, company, assigned Plays and practice. Read-only. */
export function ProfileCard({ user, me, onRetry }: ProfileCardProps) {
  const logOutNow = useLogOut(user ? user.id : null);
  return (
    <section
      aria-labelledby="profile-title"
      className={`${CARD} flex flex-col gap-5 p-6`}
    >
      <h2 id="profile-title" className="text-lg font-semibold">
        Profile
      </h2>

      {!user ? (
        <div className="flex flex-col items-start gap-3">
          <p className="text-sm text-muted">
            Nobody is chosen yet. Choose a company and a person to see the
            profile.
          </p>
          <Link
            href="/onboarding"
            className={`${OUTLINE_BUTTON} h-10 px-4 text-sm`}
          >
            Choose a user
          </Link>
        </div>
      ) : (
        <>
          <div className="flex items-center gap-4">
            <span
              aria-hidden="true"
              className="inline-flex size-14 shrink-0 items-center justify-center rounded-full bg-primary text-lg font-semibold text-primary-foreground"
            >
              {initials(user.displayName)}
            </span>
            <div className="flex min-w-0 flex-col">
              <p className="truncate text-xl font-semibold">
                {user.displayName}
              </p>
              <p className="truncate text-sm text-muted">{user.companyName}</p>
            </div>
          </div>

          {me.status === "loading" && (
            <SkeletonRows label="Loading your profile" rows={3} height="h-5" />
          )}
          {me.status === "error" && (
            <LoadError message={me.message} onRetry={onRetry} />
          )}
          {me.status === "ready" && (
            <dl className="grid grid-cols-[9rem_1fr] gap-x-3 gap-y-2.5 text-sm">
              <dt className={LABEL}>Username</dt>
              <dd className="break-all">{me.data.username}</dd>
              <dt className={LABEL}>Company</dt>
              <dd>{me.data.company_name}</dd>
              <dt className={LABEL}>Assigned Plays</dt>
              <dd>
                {me.data.plays.length === 0 ? (
                  "None"
                ) : (
                  <ul className="flex flex-col gap-1">
                    {me.data.plays.map((title) => (
                      <li key={title}>{title}</li>
                    ))}
                  </ul>
                )}
              </dd>
              <dt className={LABEL}>Practice submissions</dt>
              <dd>{me.data.submissions}</dd>
            </dl>
          )}

          <div className="flex flex-col gap-2 border-t border-border pt-4">
            <p className="text-sm text-muted">
              These details come from your company&apos;s Reps account and
              cannot be changed here.
            </p>
            <div className="flex flex-wrap gap-2.5">
              <Link
                href="/onboarding"
                className={`${OUTLINE_BUTTON} h-10 px-4 text-sm`}
              >
                Change user
              </Link>
              <button
                type="button"
                onClick={logOutNow}
                className={`${OUTLINE_BUTTON} group h-10 px-4 text-sm hover:border-danger hover:text-danger`}
              >
                <LogOut
                  className="size-4 transition-transform duration-200 group-hover:translate-x-0.5"
                  aria-hidden="true"
                />
                Log out
              </button>
            </div>
          </div>
        </>
      )}
    </section>
  );
}
