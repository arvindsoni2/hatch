"use client";
import { useClientValue } from "@/hooks/useClientValue";

let onlineValue: boolean | null = null;

const onlineStore = {
  subscribe: (onChange: () => void) => {
    const setOnline = () => {
      onlineValue = navigator.onLine;
      onChange();
    };
    const setOffline = () => {
      onlineValue = false;
      onChange();
    };
    window.addEventListener("online", setOnline);
    window.addEventListener("offline", setOffline);
    return () => {
      window.removeEventListener("online", setOnline);
      window.removeEventListener("offline", setOffline);
    };
  },
  getSnapshot: () => (onlineValue === null ? navigator.onLine : onlineValue),
  getServerSnapshot: () => true,
};

export function OfflineIndicator() {
  const isOffline = !useClientValue(onlineStore);

  if (!isOffline) return null;

  return (
    <div className="fixed top-0 left-0 right-0 z-[60] bg-amber-500 text-white text-center py-2 text-sm font-medium">
      {"You're offline — showing cached data"}
    </div>
  );
}
