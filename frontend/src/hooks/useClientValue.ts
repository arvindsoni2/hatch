"use client";

import { useSyncExternalStore } from "react";

export interface ClientStore<T> {
  subscribe: (onChange: () => void) => () => void;
  getSnapshot: () => T;
  getServerSnapshot: () => T;
}

export function useClientValue<T>(store: ClientStore<T>): T {
  return useSyncExternalStore(store.subscribe, store.getSnapshot, store.getServerSnapshot);
}

export type Theme = "light" | "dark";

const themeListeners = new Set<() => void>();
let themeValue: Theme | null = null;
let themeSubscribers = 0;

function readTheme(): Theme {
  if (themeValue !== null) return themeValue;
  if (typeof window === "undefined") return "light";
  const stored = localStorage.getItem("theme");
  const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
  return stored === "dark" || (!stored && prefersDark) ? "dark" : "light";
}

function applyTheme(theme: Theme) {
  themeValue = theme;
  document.documentElement.classList.toggle("dark", theme === "dark");
  document.documentElement.setAttribute("data-theme", theme);
  localStorage.setItem("theme", theme);
}

export function setTheme(theme: Theme) {
  applyTheme(theme);
  for (const listener of themeListeners) listener();
}

export const themeStore: ClientStore<Theme> = {
  subscribe: (onChange) => {
    themeSubscribers += 1;
    if (themeSubscribers === 1) themeValue = null;
    themeListeners.add(onChange);
    const onStorage = () => {
      themeValue = null;
      onChange();
    };
    window.addEventListener("storage", onStorage);
    return () => {
      themeListeners.delete(onChange);
      window.removeEventListener("storage", onStorage);
      themeSubscribers -= 1;
      if (themeSubscribers === 0) themeValue = null;
    };
  },
  getSnapshot: readTheme,
  getServerSnapshot: () => "light",
};

export function greetingForHour(hour: number): string {
  if (hour >= 5 && hour < 12) return "Good morning";
  if (hour >= 12 && hour < 17) return "Good afternoon";
  if (hour >= 17 && hour < 21) return "Good evening";
  return "Good night";
}

export const greetingStore: ClientStore<string> = {
  subscribe: (onChange) => {
    const id = window.setInterval(onChange, 60_000);
    return () => window.clearInterval(id);
  },
  getSnapshot: () => greetingForHour(new Date().getHours()),
  getServerSnapshot: () => "Welcome",
};

let nowValue = 0;
let nowSubscribers = 0;
const nowListeners = new Set<() => void>();

export const nowStore: ClientStore<number> = {
  subscribe: (onChange) => {
    nowSubscribers += 1;
    if (nowSubscribers === 1) nowValue = Date.now();
    nowListeners.add(onChange);
    const id = window.setInterval(() => {
      nowValue = Date.now();
      for (const listener of nowListeners) listener();
    }, 60_000);
    return () => {
      nowListeners.delete(onChange);
      window.clearInterval(id);
      nowSubscribers -= 1;
      if (nowSubscribers === 0) nowValue = 0;
    };
  },
  getSnapshot: () => (nowValue === 0 ? (nowValue = Date.now()) : nowValue),
  getServerSnapshot: () => 0,
};
