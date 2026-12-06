// Release 0.30.0 F1: the onboarding page after a finalization error.
// A retry must never be offered for an error a retry cannot fix.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError, type AppLockStatus } from "@/lib/api";
import { ONBOARDING_STORAGE_KEY } from "@/lib/onboardingDraft";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), prefetch: vi.fn() }),
}));

const api = vi.hoisted(() => ({
  getAppLockStatus: vi.fn(),
  finalizeOnboarding: vi.fn(),
  triggerAgent: vi.fn(),
  fetchLocales: vi.fn(),
  fetchLocaleLegalFields: vi.fn(),
  fetchLocaleBoards: vi.fn(),
}));

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, ...api };
});

import OnboardingPage from "@/app/onboarding/page";

const REVIEW_STEP = 8;

function lockStatus(overrides: Partial<AppLockStatus> = {}): AppLockStatus {
  return {
    enabled: true,
    configured_source: "database",
    is_configured: true,
    is_unlocked: true,
    onboarding: { status: "in_progress", last_completed_step: "skills" },
    ...overrides,
  } as AppLockStatus;
}

function seedReviewDraft() {
  sessionStorage.setItem(
    ONBOARDING_STORAGE_KEY,
    JSON.stringify({
      version: 2,
      step: REVIEW_STEP,
      selectedLocale: "uk",
      search: { target_roles: ["Fictional Upgrade Test Role"], contract_type: "any" },
      skills: { primary: [], secondary: [], certifications: [] },
      domains: { preferred: [], excluded: [] },
      experienceChoice: {
        experience: "essential",
        aiMode: "ai-later",
        backendProfile: "core",
        acknowledgement: true,
      },
      rolesSkipped: false,
      skillsSkipped: false,
      aiSetupLater: true,
      enabledBoardIds: [],
      scrapeIntervalHours: 6,
    }),
  );
}

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <OnboardingPage />
    </QueryClientProvider>,
  );
}

async function finishReview() {
  const finish = await screen.findByRole("button", {
    name: /continue to protect workspace|finish|complete/i,
  });
  await waitFor(() => expect(api.getAppLockStatus).toHaveBeenCalled());
  fireEvent.click(finish);
}

describe("onboarding finalization errors (F1)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    sessionStorage.clear();
    api.fetchLocales.mockResolvedValue([]);
    api.fetchLocaleLegalFields.mockResolvedValue([]);
    api.fetchLocaleBoards.mockResolvedValue([]);
    api.triggerAgent.mockResolvedValue({});
    seedReviewDraft();
  });

  it("completes onboarding when the lock was configured before onboarding", async () => {
    api.getAppLockStatus.mockResolvedValue(lockStatus());
    api.finalizeOnboarding.mockResolvedValue({
      onboarding: { status: "complete", last_completed_step: "review" },
    });

    renderPage();
    await finishReview();

    await waitFor(() => expect(api.finalizeOnboarding).toHaveBeenCalledTimes(1));
    expect(await screen.findByText(/You approve before anything goes out/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /retry finalization/i })).not.toBeInTheDocument();
  });

  it("shows the error message and no retry button for a non-password finalization error", async () => {
    const message = "Onboarding was already completed by another finalization request.";
    api.getAppLockStatus.mockResolvedValue(lockStatus());
    api.finalizeOnboarding.mockRejectedValue(
      new ApiError(
        message,
        409,
        { detail: { code: "onboarding_already_complete", message } },
        "onboarding_already_complete",
      ),
    );

    renderPage();
    await finishReview();

    await waitFor(() => expect(api.finalizeOnboarding).toHaveBeenCalledTimes(1));
    expect(await screen.findByRole("alert")).toHaveTextContent(message);
    expect(screen.queryByRole("button", { name: /retry finalization/i })).not.toBeInTheDocument();
    expect(screen.queryByText(/already configured/i)).not.toBeInTheDocument();
  });
});
