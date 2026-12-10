import { StrictMode } from "react";
import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ReadinessPage from "@/app/coach/readiness/page";

const api = vi.hoisted(() => ({
  fetchPatterns: vi.fn(),
  fetchFocusAreas: vi.fn(),
  fetchCoverageOverview: vi.fn(),
  fetchInterviewBrief: vi.fn(),
  dismissPattern: vi.fn(),
  undoPatternDismissal: vi.fn(),
  patchFocusArea: vi.fn(),
  getUpcomingInterviews: vi.fn(),
}));

vi.mock("@/lib/coachReadinessApi", async () => {
  const actual = await vi.importActual<typeof import("@/lib/coachReadinessApi")>(
    "@/lib/coachReadinessApi",
  );
  return {
    ...actual,
    fetchPatterns: (...args: unknown[]) => api.fetchPatterns(...args),
    fetchFocusAreas: (...args: unknown[]) => api.fetchFocusAreas(...args),
    fetchCoverageOverview: (...args: unknown[]) => api.fetchCoverageOverview(...args),
    fetchInterviewBrief: (...args: unknown[]) => api.fetchInterviewBrief(...args),
    dismissPattern: (...args: unknown[]) => api.dismissPattern(...args),
    undoPatternDismissal: (...args: unknown[]) => api.undoPatternDismissal(...args),
    patchFocusArea: (...args: unknown[]) => api.patchFocusArea(...args),
  };
});

vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return {
    ...actual,
    getUpcomingInterviews: (...args: unknown[]) => api.getUpcomingInterviews(...args),
  };
});

vi.mock("@/lib/useDisplayTimeZone", () => ({
  useDisplayTimeZone: () => "UTC",
}));

vi.mock("@/components/coach/readiness/PracticePlan", () => ({
  PracticePlan: () => null,
}));

describe("Readiness page pattern loading", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    api.fetchFocusAreas.mockResolvedValue({ items: [], active_count: 0 });
    api.fetchCoverageOverview.mockResolvedValue({ signals: [] });
    api.getUpcomingInterviews.mockResolvedValue([]);
  });

  it("clears a failed pattern load after a later successful load", async () => {
    // StrictMode runs the mount effect twice: the first load fails, the later
    // one succeeds once its promise settles (the rejection settles first).
    api.fetchPatterns
      .mockRejectedValueOnce(new Error("patterns unavailable"))
      .mockImplementation(() => new Promise((resolve) => {
        setTimeout(() => resolve({ groups: [], include_stale: true }), 0);
      }));

    render(
      <StrictMode>
        <ReadinessPage />
      </StrictMode>,
    );

    expect(await screen.findByText("No patterns yet")).toBeVisible();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.queryByText(/Patterns are unavailable/i)).not.toBeInTheDocument();
  });
});
