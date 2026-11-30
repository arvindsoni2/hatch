import { test, expect, mockProtectedRouteApis } from "./fixtures";

const ROUTES = [
  "/today",
  "/stream",
  "/tracker",
  "/tailor",
  "/coach",
  "/jobs",
  "/prep",
  "/calendar",
  "/agents",
  "/approvals",
  "/analytics",
  "/settings/profile",
  "/settings/preferences",
  "/settings/ai",
  "/settings/resume",
  "/settings/security",
  "/settings/system",
] as const;

const THEMES = ["dark", "light"] as const;
const WIDTHS = [1440, 390] as const;

declare global {
  interface Window {
    __h5CspViolations?: Array<Record<string, unknown>>;
  }
}

for (const route of ROUTES) {
  for (const theme of THEMES) {
    for (const width of WIDTHS) {
      test(`${route} ${theme} ${width}px has no CSP violation`, async ({ page }) => {
        await page.setViewportSize({ width, height: 900 });
        await page.addInitScript((selectedTheme) => {
          window.__h5CspViolations = [];
          document.addEventListener("securitypolicyviolation", (event) => {
            window.__h5CspViolations?.push({
              blockedURI: event.blockedURI,
              directive: event.effectiveDirective,
              source: event.sourceFile,
            });
          });
          localStorage.setItem("theme", selectedTheme);
        }, theme);

        const errors: string[] = [];
        page.on("console", (message) => {
          if (message.type() === "error") errors.push(message.text());
        });
        page.on("pageerror", (error) => errors.push(error.message));

        await mockProtectedRouteApis(page);
        await page.route("**/api/system/capabilities", (apiRoute) =>
          apiRoute.fulfill({
            status: 200,
            contentType: "application/json",
            body: JSON.stringify({
              backend_profile: "core",
              ai_mode: "not_configured",
              capabilities: {
                core_backend: {
                  configured: true,
                  installed: true,
                  available: true,
                  reason: null,
                  enable_command: null,
                },
                browser_automation: {
                  configured: false,
                  installed: false,
                  available: false,
                  reason: "Optional",
                  enable_command: "hatch capabilities enable browser",
                },
                local_embeddings: {
                  configured: false,
                  installed: false,
                  available: false,
                  reason: "Optional",
                  enable_command: "hatch capabilities enable local-embeddings",
                },
                perception_advanced_coach: {
                  configured: false,
                  installed: false,
                  available: false,
                  reason: "Optional",
                  enable_command: "hatch capabilities enable perception",
                },
              },
            }),
          }),
        );
        await page.goto(route, { waitUntil: "domcontentloaded" });
        await page.waitForTimeout(800);

        const violations = await page.evaluate(
          () => window.__h5CspViolations ?? [],
        );
        expect(violations).toEqual([]);
        expect(errors).toEqual([]);
      });
    }
  }
}

test("readme preview is unavailable without the production flag", async ({ page }) => {
  const response = await page.goto("/readme-preview/onboarding");
  expect(response?.status()).toBe(404);
});
