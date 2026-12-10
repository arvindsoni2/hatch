"use client";
import { useEffect } from "react";
import { Moon, Sun } from "lucide-react";
import { setTheme, themeStore, useClientValue } from "@/hooks/useClientValue";

export function ThemeToggle() {
  const dark = useClientValue(themeStore) === "dark";

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    document.documentElement.setAttribute("data-theme", dark ? "dark" : "light");
  }, [dark]);

  const toggle = () => {
    setTheme(themeStore.getSnapshot() === "dark" ? "light" : "dark");
  };

  return (
    <button
      onClick={toggle}
      className="p-2 rounded-lg text-slate-400 hover:text-slate-600 dark:text-slate-500 dark:hover:text-slate-300 min-h-[44px] min-w-[44px] flex items-center justify-center"
      aria-label="Toggle dark mode"
    >
      {dark ? <Sun size={18} /> : <Moon size={18} />}
    </button>
  );
}
