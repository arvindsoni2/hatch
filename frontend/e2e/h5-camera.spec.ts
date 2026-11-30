import { test, expect, mockProtectedRouteApis } from "./fixtures";

test("camera flow uses a fake stream and a mocked model without CSP violations", async ({
  page,
}) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "mediaDevices", {
      configurable: true,
      value: {
        enumerateDevices: async () => [
          { kind: "videoinput", deviceId: "fake-camera" },
          { kind: "audioinput", deviceId: "fake-mic" },
        ],
        getUserMedia: async () => {
          const canvas = document.createElement("canvas");
          canvas.width = 160;
          canvas.height = 90;
          return canvas.captureStream(1);
        },
      },
    });
    localStorage.setItem("face_consent_given", "true");
    (window as Window & { __h5CspViolations?: unknown[] }).__h5CspViolations = [];
    document.addEventListener("securitypolicyviolation", (event) => {
      (window as Window & { __h5CspViolations?: unknown[] }).__h5CspViolations?.push({
        directive: event.effectiveDirective,
        uri: event.blockedURI,
      });
    });
  });

  await mockProtectedRouteApis(page);
  await page.route("**/api/coach/sessions/demo", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        id: "demo",
        application_id: null,
        company_name: "Example Ltd",
        role_title: "Delivery Lead",
        status: "active",
        overall_score: null,
        questions: [
          {
            id: "q1",
            session_id: "demo",
            question_num: 1,
            text: "Tell me about a delivery challenge.",
            category: "Behavioural",
            difficulty: "medium",
            context: null,
            model_answer: null,
            order_in_session: 1,
          },
        ],
        created_at: "2026-11-30T09:00:00Z",
        experience_version: "legacy_v1",
        conversation_state: null,
        retention_summary: null,
      }),
    }),
  );
  await page.route("**/api/coach/research**", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        company_name: "Example Ltd",
        sector: "Technology",
        website: null,
        description: "Synthetic company",
        recent_news: [],
        key_products: [],
        tech_stack_signals: [],
      }),
    }),
  );
  await page.route("**/api/coach/capabilities", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ face_analysis: true, tts: false }),
    }),
  );
  await page.route("**/mediapipe/face_landmarker.task", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/octet-stream",
      body: Buffer.from("synthetic-model-placeholder"),
    }),
  );

  await page.goto("/coach/session/demo");
  await page.getByRole("button", { name: "Video" }).click();

  await expect(page.locator("video")).toBeVisible();
  await expect(page.getByText("LIVE", { exact: true })).toBeVisible();
  expect(
    await page.evaluate(
      () => (window as Window & { __h5CspViolations?: unknown[] }).__h5CspViolations ?? [],
    ),
  ).toEqual([]);
});
