import { act, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { setTheme, themeStore, useClientValue } from "@/hooks/useClientValue";

function ThemeProbe({ label }: { label: string }) {
  const theme = useClientValue(themeStore);
  return <span>{`${label}:${theme}`}</span>;
}

describe("useClientValue theme store", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.stubGlobal("matchMedia", () => ({
      matches: false,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    }));
  });

  it("updates every subscriber when the theme changes", () => {
    render(
      <>
        <ThemeProbe label="toggle" />
        <ThemeProbe label="menu" />
      </>,
    );

    expect(screen.getByText("toggle:light")).toBeInTheDocument();
    expect(screen.getByText("menu:light")).toBeInTheDocument();

    act(() => setTheme("dark"));

    expect(screen.getByText("toggle:dark")).toBeInTheDocument();
    expect(screen.getByText("menu:dark")).toBeInTheDocument();
    expect(localStorage.getItem("theme")).toBe("dark");
  });
});
