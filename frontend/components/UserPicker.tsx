"use client";

import { useEffect, useId, useState } from "react";

import { ApiError, getCompanies, getUsers, isAbortError } from "@/lib/api";
import type { SelectedUser } from "@/lib/session";
import type { Company, UserItem } from "@/lib/types";

const LOAD_FAILED = "The list could not be loaded. Please try again.";

interface UserPickerProps {
  /** Called with the chosen user, or null when the choice is cleared. */
  onChange: (user: SelectedUser | null) => void;
  /** The company to show first, for example when switching user on the search page. */
  initialCompanyId?: string;
}

type Loadable<T> =
  | { status: "loading" }
  | { status: "ready"; items: T[] }
  | { status: "error"; message: string };

function messageOf(error: unknown): string {
  return error instanceof ApiError ? error.message : LOAD_FAILED;
}

const FIELD_CLASS =
  "h-11 w-full rounded-lg border border-border bg-surface px-3 text-base text-foreground " +
  "transition-colors duration-150 hover:border-muted " +
  "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary " +
  "disabled:cursor-not-allowed disabled:opacity-50";

export function UserPicker({
  onChange,
  initialCompanyId = "",
}: UserPickerProps) {
  const companyFieldId = useId();
  const userFieldId = useId();
  const [companies, setCompanies] = useState<Loadable<Company>>({
    status: "loading",
  });
  const [companyId, setCompanyId] = useState(initialCompanyId);
  const [users, setUsers] = useState<Loadable<UserItem>>({
    status: "ready",
    items: [],
  });
  const [userId, setUserId] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    getCompanies(controller.signal)
      .then((items) => setCompanies({ status: "ready", items }))
      .catch((error: unknown) => {
        if (!isAbortError(error)) {
          setCompanies({ status: "error", message: messageOf(error) });
        }
      });
    return () => controller.abort();
  }, [attempt]);

  useEffect(() => {
    if (!companyId) {
      return;
    }
    const controller = new AbortController();
    getUsers(companyId, controller.signal)
      .then((items) => setUsers({ status: "ready", items }))
      .catch((error: unknown) => {
        if (!isAbortError(error)) {
          setUsers({ status: "error", message: messageOf(error) });
        }
      });
    return () => controller.abort();
  }, [companyId, attempt]);

  function handleCompany(nextCompanyId: string) {
    setCompanyId(nextCompanyId);
    setUserId("");
    setUsers(
      nextCompanyId ? { status: "loading" } : { status: "ready", items: [] },
    );
    onChange(null);
  }

  function handleUser(nextUserId: string) {
    setUserId(nextUserId);
    const company =
      companies.status === "ready"
        ? companies.items.find((item) => item.id === companyId)
        : null;
    const user =
      users.status === "ready"
        ? users.items.find((item) => item.id === nextUserId)
        : null;
    onChange(
      company && user
        ? {
            id: user.id,
            displayName: user.display_name,
            companyId: company.id,
            companyName: company.name,
          }
        : null,
    );
  }

  function retry() {
    setCompanies({ status: "loading" });
    if (companyId) {
      setUsers({ status: "loading" });
    }
    setAttempt((count) => count + 1);
  }

  const error =
    companies.status === "error"
      ? companies.message
      : users.status === "error"
        ? users.message
        : null;
  const userItems = users.status === "ready" ? users.items : [];
  const noUsers =
    Boolean(companyId) && users.status === "ready" && userItems.length === 0;

  return (
    <div className="flex flex-col gap-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="flex flex-col gap-1.5">
          <label htmlFor={companyFieldId} className="text-sm font-medium">
            Company
          </label>
          {companies.status === "loading" ? (
            <div
              className="h-11 animate-pulse rounded-lg bg-border"
              aria-hidden="true"
            />
          ) : (
            <select
              id={companyFieldId}
              className={FIELD_CLASS}
              value={companyId}
              disabled={companies.status !== "ready"}
              onChange={(event) => handleCompany(event.target.value)}
            >
              <option value="">Choose a company</option>
              {companies.status === "ready" &&
                companies.items.map((company) => (
                  <option key={company.id} value={company.id}>
                    {company.name}
                  </option>
                ))}
            </select>
          )}
        </div>

        <div className="flex flex-col gap-1.5">
          <label htmlFor={userFieldId} className="text-sm font-medium">
            User
          </label>
          {users.status === "loading" ? (
            <div
              className="h-11 animate-pulse rounded-lg bg-border"
              aria-hidden="true"
            />
          ) : (
            <select
              id={userFieldId}
              className={FIELD_CLASS}
              value={userId}
              disabled={!companyId || users.status !== "ready" || noUsers}
              onChange={(event) => handleUser(event.target.value)}
            >
              <option value="">
                {companyId ? "Choose a user" : "Choose a company first"}
              </option>
              {userItems.map((user) => (
                <option key={user.id} value={user.id}>
                  {user.display_name} ({user.username})
                </option>
              ))}
            </select>
          )}
        </div>
      </div>

      {noUsers && (
        <p className="text-sm text-muted">This company has no active users.</p>
      )}
      {error && (
        <div
          role="alert"
          className="flex flex-wrap items-center gap-3 text-sm text-danger"
        >
          <span>{error}</span>
          <button
            type="button"
            onClick={retry}
            className="rounded-sm underline underline-offset-2 hover:no-underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
          >
            Try again
          </button>
        </div>
      )}
    </div>
  );
}
