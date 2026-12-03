import { expect, test, type Page } from "@playwright/test";
import { mkdir, stat } from "node:fs/promises";
import path from "node:path";

import {
  readinessCoverage,
  readinessFocus,
  readinessPatterns,
  readinessPlan,
  screenshotDisplayTimeZone,
  syntheticApplication,
  syntheticBrief,
  syntheticDebrief,
  syntheticMemory,
  syntheticModelDiscovery,
  syntheticModelTiers,
  syntheticProviders,
  syntheticSetupStatus,
  syntheticStories,
} from "../src/demo/screenshotFixtures";

const ROOT = path.resolve(__dirname, "../..");
const IMAGE_DIR = path.join(ROOT, "docs/visual-evidence/readme");

// The date in the docs/releases/v0.20.0.md heading, at 09:30 UTC.
const RELEASE_DATE = new Date("2026-12-04T09:30:00Z");
const DESKTOP = { width: 1440, height: 1000 };
const PHONE = { width: 390, height: 844 };
const MIN_IMAGE_BYTES = 20 * 1024;

const SCREENS = [
  "onboarding",
  "today-ready",
  "pipeline",
  "applications",
  "cv-studio",
  "interview-prep",
] as const;

const APP_LOCK = {
  enabled: false,
  configured_source: "none",
  is_configured: false,
  is_unlocked: true,
  onboarding: { status: "complete" },
  password_policy: {
    min_length: 12,
    max_length: 128,
    require_letter: true,
    require_number: true,
    reject_edge_whitespace: true,
  },
};

const PROFILE = {
  onboarding_required: false,
  candidate_name: "Mira",
  has_resume: true,
  llm_provider: "cloud",
  target_roles: ["Delivery Lead"],
};

const PIPELINE = {
  discovered: 2,
  scored: 2,
  shortlisted: 1,
  tailored: 1,
  approved: 0,
  coach_sessions: 2,
};

function json(body: unknown, status = 200) {
  return {
    status,
    contentType: "application/json",
    body: JSON.stringify(body),
  };
}

async function prepare(page: Page, theme: "dark" | "light", viewport = DESKTOP) {
  await page.setViewportSize(viewport);
  await page.addInitScript((value) => {
    try {
      localStorage.setItem("theme", value);
    } catch {
      // Storage can be unavailable; the app falls back to dark.
    }
  }, theme);
  await page.addInitScript(() => {
    document.addEventListener("DOMContentLoaded", () => {
      const style = document.createElement("style");
      style.textContent =
        "*,*::before,*::after{animation:none!important;transition:none!important;scroll-behavior:auto!important}";
      document.head.appendChild(style);
    });
  });
  await page.clock.setFixedTime(RELEASE_DATE);
}

function watchCsp(page: Page) {
  const violations: string[] = [];
  page.on("console", (message) => {
    if (message.text().includes("Content Security Policy")) {
      violations.push(message.text());
    }
  });
  return violations;
}

async function recordUnmatchedApi(page: Page) {
  const unmatched: string[] = [];
  // Registered first so every later, specific route takes precedence.
  await page.route("**/api/**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    unmatched.push(`${request.method()} ${url.pathname}${url.search}`);
    await route.fulfill(json({ detail: "unmatched screenshot request" }, 404));
  });
  return unmatched;
}

async function mockCommon(page: Page) {
  await page.route("**/api/app-lock/status", (route) => route.fulfill(json(APP_LOCK)));
  await page.route("**/api/v2/profile/status", (route) => route.fulfill(json(PROFILE)));
  await page.route("**/api/setup/status", (route) => route.fulfill(json(syntheticSetupStatus)));
  await page.route("**/api/agents/approvals/pending", (route) => route.fulfill(json([])));
  await page.route("**/api/agents/dashboard/pipeline", (route) => route.fulfill(json(PIPELINE)));
  await page.route("**/api/coach/sessions?*", (route) => route.fulfill(json([])));
  await page.route("**/api/async-jobs?*", (route) => route.fulfill(json([])));
  await page.route("**/api/coach/readiness/display-timezone", (route) =>
    route.fulfill(json({ display_timezone: screenshotDisplayTimeZone })),
  );
}

async function mockReadiness(page: Page) {
  await page.route("**/api/coach/readiness/patterns?*", (route) =>
    route.fulfill(json(readinessPatterns)),
  );
  await page.route("**/api/coach/readiness/focus-areas", (route) =>
    route.fulfill(json(readinessFocus)),
  );
  await page.route("**/api/coach/readiness/coverage/overview", (route) =>
    route.fulfill(json(readinessCoverage)),
  );
  await page.route("**/api/coach/readiness/plans", (route) =>
    route.fulfill(json(readinessPlan)),
  );
  await page.route("**/api/interviews/upcoming?*", (route) =>
    route.fulfill(json([syntheticApplication.interviews[0]])),
  );
  await page.route("**/api/coach/readiness/rounds/*/brief", (route) =>
    route.fulfill(json(syntheticBrief)),
  );
}

async function capture(page: Page, name: string, fullPage = true) {
  await mkdir(IMAGE_DIR, { recursive: true });
  const filePath = path.join(IMAGE_DIR, `${name}.png`);
  await page.screenshot({ path: filePath, fullPage });
  const info = await stat(filePath);
  expect(info.size, `${name}.png should be larger than 20 KB`).toBeGreaterThan(MIN_IMAGE_BYTES);
}

async function expectNoStrayRequests(unmatched: string[], csp: string[]) {
  expect(unmatched, "every API request must be mocked").toEqual([]);
  expect(csp, "no Content Security Policy violations").toEqual([]);
}

test.describe("README screenshots", () => {
  test.beforeAll(() => {
    if (process.env.HATCH_README_PREVIEW !== "1") {
      throw new Error(
        "Start the preview server with HATCH_README_PREVIEW=1 and run this spec with the same environment.",
      );
    }
  });

  for (const screen of SCREENS) {
    test(`captures ${screen}.png`, async ({ page }) => {
      const unmatched = await recordUnmatchedApi(page);
      const csp = watchCsp(page);
      await prepare(page, "dark");
      await mockCommon(page);

      await page.goto(`/readme-preview/${screen}`, { waitUntil: "networkidle" });
      await expect(page.getByTestId(`readme-preview-${screen}`)).toBeVisible();
      await expect(page.locator("body")).not.toContainText("Application error");

      // The Kanban board is wider than the viewport; keep the capture at 1440.
      await capture(page, screen, screen !== "applications");
      await expectNoStrayRequests(unmatched, csp);
    });
  }

  for (const theme of ["dark", "light"] as const) {
    test(`captures readiness-${theme}.png`, async ({ page }) => {
      const unmatched = await recordUnmatchedApi(page);
      const csp = watchCsp(page);
      await prepare(page, theme);
      await mockCommon(page);
      await mockReadiness(page);

      await page.goto("/coach/readiness", { waitUntil: "networkidle" });
      await expect(page.getByRole("heading", { name: "Interview readiness" })).toBeVisible();
      await expect(page.getByText("This week's plan")).toBeVisible();
      await expect(page.getByText("Focus areas", { exact: true })).toBeVisible();

      await capture(page, `readiness-${theme}`);
      await expectNoStrayRequests(unmatched, csp);
    });
  }

  test("captures readiness-phone-dark.png", async ({ page }) => {
    const unmatched = await recordUnmatchedApi(page);
    const csp = watchCsp(page);
    await prepare(page, "dark", PHONE);
    await mockCommon(page);
    await mockReadiness(page);

    await page.goto("/coach/readiness", { waitUntil: "networkidle" });
    await expect(page.getByRole("heading", { name: "Interview readiness" })).toBeVisible();
    await expect(page.getByText("This week's plan")).toBeVisible();

    await capture(page, "readiness-phone-dark", false);
    await expectNoStrayRequests(unmatched, csp);
  });

  test("captures interview-brief.png", async ({ page }) => {
    const unmatched = await recordUnmatchedApi(page);
    const csp = watchCsp(page);
    await prepare(page, "dark");
    await mockCommon(page);
    await page.route("**/api/coach/readiness/rounds/*/brief", (route) =>
      route.fulfill(json(syntheticBrief)),
    );

    await page.goto("/readme-preview/interview-brief", { waitUntil: "networkidle" });
    await expect(
      page.getByRole("heading", { name: "Behavioural interview with Northstar Systems" }),
    ).toBeVisible();
    await expect(page.getByText("Likely questions")).toBeVisible();

    await capture(page, "interview-brief");
    await expectNoStrayRequests(unmatched, csp);
  });

  test("captures debrief-saved.png", async ({ page }) => {
    const unmatched = await recordUnmatchedApi(page);
    const csp = watchCsp(page);
    await prepare(page, "dark");
    await mockCommon(page);
    await page.route("**/api/stories?*", (route) => route.fulfill(json(syntheticStories)));
    await page.route("**/api/coach/readiness/rounds/*/debrief", (route) =>
      route.fulfill(json(syntheticDebrief)),
    );

    await page.goto("/readme-preview/debrief-saved", { waitUntil: "networkidle" });
    await expect(page.getByRole("heading", { name: "How did it go?" })).toBeVisible();
    await expect(page.getByText("Suggestions from this debrief")).toBeVisible();

    await capture(page, "debrief-saved");
    await expectNoStrayRequests(unmatched, csp);
  });

  test("captures what-hatch-remembers.png", async ({ page }) => {
    const unmatched = await recordUnmatchedApi(page);
    const csp = watchCsp(page);
    await prepare(page, "dark");
    await mockCommon(page);
    await page.route("**/api/coach/readiness/memory", (route) => route.fulfill(json(syntheticMemory)));

    await page.goto("/settings/privacy/remembers", { waitUntil: "networkidle" });
    await expect(page.getByRole("heading", { name: "What Hatch remembers", level: 2 }).first()).toBeVisible();
    await expect(
      page.getByRole("heading", { name: "Delete all Coach readiness data" }),
    ).toBeVisible();

    await capture(page, "what-hatch-remembers");
    await expectNoStrayRequests(unmatched, csp);
  });

  test("captures ai-capabilities.png", async ({ page }) => {
    const unmatched = await recordUnmatchedApi(page);
    const csp = watchCsp(page);
    await prepare(page, "dark");
    await mockCommon(page);
    await page.route("**/api/setup/providers", (route) => route.fulfill(json(syntheticProviders)));
    await page.route("**/api/setup/models/discovery", (route) =>
      route.fulfill(json(syntheticModelDiscovery)),
    );
    await page.route("**/api/coach/readiness/model-tiers", (route) =>
      route.fulfill(json(syntheticModelTiers)),
    );

    await page.goto("/settings/ai", { waitUntil: "networkidle" });
    await expect(page.getByRole("heading", { name: "AI & Capabilities" })).toBeVisible();
    await expect(page.getByText("Local model tiers")).toBeVisible();

    await capture(page, "ai-capabilities");
    await expectNoStrayRequests(unmatched, csp);
  });
});
