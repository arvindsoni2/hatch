"use client";

import { greetingStore, useClientValue } from "@/hooks/useClientValue";

export function TimeGreeting({ name }: { name?: string | null }) {
  const greeting = useClientValue(greetingStore);
  const suffix = name ? `, ${name.split(" ")[0]}.` : ".";
  return <>{greeting + suffix}</>;
}
