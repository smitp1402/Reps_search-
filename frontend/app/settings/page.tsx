"use client";

import { AppearanceCard } from "@/components/AppearanceCard";
import { AppShell } from "@/components/AppShell";
import { ProfileCard } from "@/components/ProfileCard";
import { VoiceCard } from "@/components/VoiceCard";
import { getMe } from "@/lib/api";
import { useSessions } from "@/lib/useSessions";
import { useLoad } from "@/lib/useLoad";
import { useSelectedUser } from "@/lib/useSelectedUser";

/**
 * The sales user's own settings: who they are, how the app looks, and the voice.
 * Nothing here changes the search itself. The fixed texts and the score limit belong
 * to whoever runs the product and are not shown in the app.
 */
export default function SettingsPage() {
  const { user } = useSelectedUser();
  const me = useLoad(user ? user.id : null, (signal) =>
    getMe(user?.id ?? "", signal),
  );
  const sessions = useSessions(user ? user.id : null);

  return (
    <AppShell
      active="settings"
      user={user}
      plays={me.state.status === "ready" ? me.state.data.plays : null}
      sessions={sessions}
    >
      <main className="flex min-h-0 flex-1 flex-col gap-6 px-1 py-2 lg:overflow-y-auto lg:px-6 lg:py-6">
        <header className="flex flex-col gap-2">
          <h1 className="text-3xl font-bold tracking-tight">Settings</h1>
          <p className="text-base text-muted">
            Your profile, and how the app looks and sounds on this device.
          </p>
        </header>

        <div className="grid max-w-5xl items-start gap-5 xl:grid-cols-2">
          <ProfileCard user={user} me={me.state} onRetry={me.retry} />
          <div className="flex flex-col gap-5">
            <AppearanceCard />
            <VoiceCard />
          </div>
        </div>
      </main>
    </AppShell>
  );
}
