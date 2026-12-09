"use client";

import { useEffect, useSyncExternalStore, useState } from "react";

import { SectionCard } from "@/components/ui/section-card";
import { SettingsShell } from "@/components/settings/SettingsShell";
import { fetchDisplayTimeZone } from "@/lib/coachReadinessApi";
import { browserTimeZone } from "@/lib/formatInterviewTime";

// The browser zone is only known after hydration; the server renders UTC.
function subscribeToTimeZone(): () => void {
  return () => {};
}

function getBrowserTimeZone(): string {
  return browserTimeZone();
}

function getServerTimeZone(): string {
  return "UTC";
}

export default function GeneralSettingsPage() {
  const [configured, setConfigured] = useState<string | null>(null);
  const browserZone = useSyncExternalStore(
    subscribeToTimeZone,
    getBrowserTimeZone,
    getServerTimeZone,
  );

  useEffect(() => {
    void fetchDisplayTimeZone()
      .then(setConfigured)
      .catch(() => setConfigured(null));
  }, []);

  return (
    <SettingsShell
      activeHref="/settings/general"
      title="General"
      description="Workspace-wide display settings."
    >
      <SectionCard title="Time zone">
        <p className="m-0 text-sm text-[var(--text)]">
          {configured ? `Display timezone: ${configured}` : `This browser: ${browserZone}`}
        </p>
        <p className="mb-0 mt-1 text-sm text-[var(--text-dim)]">
          Interview times are stored as UTC and shown in this zone, with its abbreviation.
        </p>
      </SectionCard>
    </SettingsShell>
  );
}
