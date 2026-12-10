"use client";

import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { APP_LOCK_QUERY_KEY, getAppLockStatus } from "@/lib/api";
import { HatchNavShell } from "@/components/hatch/HatchNavShell";
import { HatchTopBarSlot } from "@/components/hatch/HatchTopBarSlot";
import { HatchMobileBar } from "@/components/hatch/HatchMobileBar";
import { OnboardingGate } from "@/components/OnboardingGate";
import { OfflineIndicator } from "@/components/OfflineIndicator";
import { InstallPrompt } from "@/components/InstallPrompt";
import { CommandPalette } from "@/components/CommandPalette";
import { SetupStatusBanner } from "@/components/setup/SetupStatusBanner";

export function AppLockGate({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const isUnlockRoute = pathname === "/unlock";
  const isOnboardingRoute = pathname.startsWith("/onboarding");
  const { data, isLoading, isError } = useQuery({
    queryKey: APP_LOCK_QUERY_KEY,
    queryFn: getAppLockStatus,
    retry: 1,
  });
  const isFirstRun = Boolean(
    data?.enabled
    && data.configured_source === "none"
    && data.onboarding?.status !== "complete",
  );
  const [slowCheck, setSlowCheck] = useState(false);
  const [wasLoading, setWasLoading] = useState(isLoading);
  if (wasLoading !== isLoading) {
    setWasLoading(isLoading);
    setSlowCheck(false);
  }

  useEffect(() => {
    if (!isLoading) return;
    const timer = window.setTimeout(() => setSlowCheck(true), 4000);
    return () => window.clearTimeout(timer);
  }, [isLoading]);


  useEffect(() => {
    const allowLockedOnboarding = isOnboardingRoute && isFirstRun;
    if (!isUnlockRoute && !isOnboardingRoute && isFirstRun) {
      router.replace("/onboarding");
    } else if (
      !isUnlockRoute
      && !allowLockedOnboarding
      && data?.enabled
      && !data.is_unlocked
    ) {
      const next = encodeURIComponent(pathname || "/today");
      router.replace(`/unlock?next=${next}`);
    }
    if (isUnlockRoute && data && (!data.enabled || data.is_unlocked)) {
      router.replace("/today");
    }
  }, [data, isFirstRun, isOnboardingRoute, isUnlockRoute, pathname, router]);

  if (isUnlockRoute) {
    return <main className="min-h-screen">{children}</main>;
  }
  if (isLoading || (data?.enabled && !data.is_unlocked)) {
    if (
      isOnboardingRoute
      && isFirstRun
    ) {
      return (
        <main className="min-h-[100dvh]" id="main-content" tabIndex={-1}>
          {children}
        </main>
      );
    }
    return (
      <div className="grid min-h-screen place-items-center" style={{ background: "var(--bg)" }}>
        <div className="max-w-sm px-6 text-center text-sm text-[var(--text-muted)]" role="status">
          {slowCheck
            ? "Still checking the local backend. Make sure Hatch is running."
            : "Checking app lock..."}
        </div>
      </div>
    );
  }
  if (isOnboardingRoute) {
    return (
      <main className="min-h-[100dvh]" id="main-content" tabIndex={-1}>
        {children}
      </main>
    );
  }
  if (isError) {
    return (
      <div className="grid min-h-screen place-items-center p-6" style={{ background: "var(--bg)" }}>
        <p className="text-sm" style={{ color: "var(--text-muted)" }}>
          Hatch could not verify the lock state. Check the backend is running, then reload this page.
        </p>
      </div>
    );
  }

  return (
    <>
      <a
        className="fixed left-4 top-4 z-[300] -translate-y-24 rounded-[var(--radius-control)] bg-[var(--accent)] px-4 py-2 font-semibold text-[var(--on-accent)] transition-transform focus:translate-y-0"
        href="#main-content"
      >
        Skip to main content
      </a>
      <OnboardingGate />
      <OfflineIndicator />
      <div className="flex" style={{ minHeight: "100vh" }}>
        <HatchNavShell />
        <div className="flex flex-col flex-1 min-w-0">
          <SetupStatusBanner />
          <HatchMobileBar />
          <HatchTopBarSlot />
          <main
            className="flex-1 px-4 py-6 pb-24 md:px-8 md:py-6 md:pb-8"
            id="main-content"
            tabIndex={-1}
          >
            {children}
          </main>
        </div>
      </div>
      <InstallPrompt />
      <CommandPalette />
    </>
  );
}
