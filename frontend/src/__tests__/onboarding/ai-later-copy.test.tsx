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
  setupAppLock: vi.fn(),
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
const PASSWORD = "fictional-pass-1";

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
      search: { target_roles: ["Fictional Test Role"], contract_type: "any" },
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

async function clickButton(name: RegExp | string) {
  await waitFor(() => expect(api.getAppLockStatus).toHaveBeenCalled());
  fireEvent.click(await screen.findByRole("button", { name }));
}

describe("onboarding AI-later copy (F4)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    sessionStorage.clear();
    api.fetchLocales.mockResolvedValue([]);
    api.fetchLocaleLegalFields.mockResolvedValue([]);
    api.fetchLocaleBoards.mockResolvedValue([]);
    api.setupAppLock.mockResolvedValue({
      unlocked: true,
      onboarding: { status: "finalization_pending", last_completed_step: "protect-workspace" },
    });
    api.triggerAgent.mockResolvedValue({});
    seedReviewDraft();
  });

  it("success screen says Scout starts after AI setup when the trigger is refused", async () => {
    api.getAppLockStatus.mockResolvedValue(lockStatus());
    api.finalizeOnboarding.mockResolvedValue({
      onboarding: { status: "complete", last_completed_step: "review" },
    });
    api.triggerAgent.mockRejectedValue(new ApiError("Scout is unavailable.", 503, null));

    renderPage();
    await clickButton(/finish setup/i);

    expect(await screen.findByText("Scout starts after you set up AI")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Scout starts after you set up AI" })).toHaveAttribute(
      "href",
      "/settings/ai",
    );
    expect(screen.getByText(/Scout will scan 0 uk boards once AI is set up/i)).toBeInTheDocument();
    expect(screen.queryByText(/right now/i)).not.toBeInTheDocument();
    expect(screen.getByText("Set up later (No AI)")).toBeInTheDocument();
    expect(screen.queryByText("Scout agent running")).not.toBeInTheDocument();
  });

  it("success screen says Scout agent running when the trigger is accepted", async () => {
    api.getAppLockStatus.mockResolvedValue(lockStatus());
    api.finalizeOnboarding.mockResolvedValue({
      onboarding: { status: "complete", last_completed_step: "review" },
    });

    renderPage();
    await clickButton(/finish setup/i);

    expect(await screen.findByText("Scout agent running")).toBeInTheDocument();
    expect(screen.getByText(/Scout is scanning 0 uk boards right now/i)).toBeInTheDocument();
    expect(screen.queryByText("Scout starts after you set up AI")).not.toBeInTheDocument();
  });

  it("review shows Set up later when AI is deferred", async () => {
    api.getAppLockStatus.mockResolvedValue(lockStatus());

    renderPage();

    await waitFor(() => expect(api.getAppLockStatus).toHaveBeenCalled());
    expect(await screen.findByText("Set up later (No AI)")).toBeInTheDocument();
    expect(screen.queryByText(/llamacpp -/)).not.toBeInTheDocument();
  });

  it("review button says Finish setup when no password step follows", async () => {
    api.getAppLockStatus.mockResolvedValue(lockStatus());

    renderPage();

    expect(await screen.findByRole("button", { name: "Finish setup" })).toBeInTheDocument();
    expect(screen.getByText("Check what Hatch will save, then finish setup.")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Continue to protect workspace" }),
    ).not.toBeInTheDocument();
  });

  it("keeps a non-password finalize error on review when a password step was required", async () => {
    const message = "A different onboarding finalization is already in progress.";
    api.getAppLockStatus.mockResolvedValue(
      lockStatus({
        is_configured: false,
        configured_source: "none",
      }),
    );
    api.finalizeOnboarding.mockRejectedValue(
      new ApiError(
        message,
        409,
        { detail: { code: "finalization_conflict", message } },
        "finalization_conflict",
      ),
    );

    renderPage();
    await clickButton("Continue to protect workspace");

    fireEvent.change(await screen.findByLabelText("Password"), {
      target: { value: PASSWORD },
    });
    fireEvent.change(screen.getByLabelText("Confirm password"), {
      target: { value: PASSWORD },
    });
    fireEvent.click(screen.getByRole("button", { name: "Set password and finish" }));

    await waitFor(() => expect(api.finalizeOnboarding).toHaveBeenCalledTimes(1));
    expect(await screen.findByRole("alert")).toHaveTextContent(message);
    expect(screen.queryByLabelText("Password")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /retry finalization/i })).not.toBeInTheDocument();
  });
});
