# R2 evidence — README and release screenshots for 0.20.0

Task / spec sections / ACs: R2, §2, §4 (Q6), §10, §11–§14. Base: `8d0c42c2e200b41adaea53f68a20cdd76ecf6767` (`origin/main`); repair cycle 1 updated the branch from `81aedb0b82443f1499f6d9e9cb3ebfdfe5b82e96`. Branch: `refresh/r2-screenshots`.

OpenCode version · model ID · effort · switches: OpenCode `2.4.2`; model `opencode-go/deepseek-v4.1-flash`; harness-managed effort; no model switch.

No protected spec or plan was edited or staged. No product component, product page, API client, `playwright.config.ts`, middleware or `docs/visual-evidence/coach-phase2-design/` file changed. No backend was running. No `data/`, `.env*`, `${HATCH_HOME}`, real CV or transcript content was read.

R1 follow-up PR #131 merged before the repair cycle. The Screenshots section is now applied to `docs/releases/v0.20.0.md`; the AI & Capabilities image intentionally has no opt-in caption.

## Files changed

- `frontend/e2e/readme-screenshots.spec.ts` — release-date clock, fixed viewports, theme init, API allow-list recorder, CSP listener, Phase 2 captures and 20 KB checks.
- `frontend/src/demo/screenshotFixtures.ts` (new) — fictional readiness, brief, debrief, memory, provider and model-tier data.
- `frontend/src/app/readme-preview/[screen]/page.tsx` — two preview entries that render the real `InterviewBrief` and `DebriefForm` components; no product page changed.
- `docs/visual-evidence/readme/*.png` — six regenerated images and seven new images.
- `README.md` — one Interview readiness block; six existing image blocks kept.
- `docs/releases/v0.20.0.md` — Screenshots section with relative image paths.
- `docs/implementation-reports/security-refresh/R2-evidence.md` — this report.

## Capture setup

- Release clock: `2026-12-02T09:30:00Z`, from the `docs/releases/v0.20.0.md` heading `# Hatch v0.20.0 — 2026-12-02`. One `RELEASE_DATE` constant; every test sets it before navigation.
- Theme: `localStorage.setItem("theme", "dark" | "light")` in `page.addInitScript` before navigation. Only `readiness-light.png` is light.
- Viewports set in the spec with `page.setViewportSize`: `1440x1000` for desktop, `390x844` for the phone image.
- Data: the six existing images use `/readme-preview/<screen>` with `frontend/src/demo/readmeDemoData.ts`. The Phase 2 readiness, remembers and AI images open the real routes. The brief and debrief images render the real components through `/readme-preview/interview-brief` and `/readme-preview/debrief-saved` because the shipped route presents them inside the application sheet, not as standalone pages.
- Every API call was fulfilled with `page.route`. A catch-all `**/api/**` route was registered first and recorded any request that a specific route did not handle.
- CSP: every test collected console messages and asserted none contained `Content Security Policy`.

## Images

| Image | Route | Viewport | Theme | Size (KB) | Reference screen |
|---|---|---|---|---|---|
| `onboarding.png` | `/readme-preview/onboarding` | 1440x1000 | dark | 61.1 | regenerated, unchanged composition |
| `today-ready.png` | `/readme-preview/today-ready` | 1440x1000 | dark | 127.3 | regenerated, unchanged composition |
| `pipeline.png` | `/readme-preview/pipeline` | 1440x1000 | dark | 105.8 | regenerated, unchanged composition |
| `applications.png` | `/readme-preview/applications` | 1440x1000 | dark | 81.5 | regenerated, unchanged composition |
| `cv-studio.png` | `/readme-preview/cv-studio` | 1440x1000 | dark | 77.1 | regenerated, unchanged composition |
| `interview-prep.png` | `/readme-preview/interview-prep` | 1440x1000 | dark | 104.3 | regenerated, unchanged composition |
| `readiness-dark.png` | `/coach/readiness` | 1440x1000 | dark | 180.2 | `readiness-dark.png` |
| `readiness-light.png` | `/coach/readiness` | 1440x1000 | light | 178.1 | `readiness-light.png` |
| `readiness-phone-dark.png` | `/coach/readiness` | 390x844 | dark | 47.2 | `readiness-phone-dark.png` |
| `interview-brief.png` | `/readme-preview/interview-brief` | 1440x1000 | dark | 166.1 | `brief-dark.png` |
| `debrief-saved.png` | `/readme-preview/debrief-saved` | 1440x1000 | dark | 138.7 | `debrief-saved-dark.png` |
| `what-hatch-remembers.png` | `/settings/privacy/remembers` | 1440x1000 | dark | 123.3 | no reference screen |
| `ai-capabilities.png` | `/settings/ai` | 1440x1000 | dark | 125.6 | no reference screen |

All images are larger than 20 KB; the test asserts this for every capture.

## Visible differences from the design screens

Readiness:

- The real page uses the shipped, simpler Next interview card; it does not repeat the company, role, story counts or "Plan my week" copy from the design.
- Focus areas show the shipped progress bars without the design's separate criterion status text.
- Patterns use the shipped compact cards with collapsed Why?/Tips panels; the design shows an expanded tip panel and an "Older patterns" group.
- The active sidebar item is not Interview Prep on `/coach/readiness`; the shipped nav derives no active tab for this route.
- The phone image is a viewport capture so the fixed mobile bottom navigation appears at the bottom; the design is a full-page phone capture without it.

Brief:

- Captured as the real `InterviewBrief` component in a readme-preview frame. The shipped `/applications/[id]` route renders it inside a side sheet, so there is no standalone product page to open.
- The component has no Brief/Debrief tab strip and no page breadcrumb beyond the preview frame's intentional heading.
- Three likely questions, two stories, one watch-out and one gap; the design shows five questions, three stories, two watch-outs and two gaps.
- The enhancement badge reads "Ready · tips added".

Debrief:

- Captured as the real `DebriefForm` component in a readme-preview frame, for the same reason as the brief.
- The component has no page title or Brief/Debrief tab strip.
- The shipped component asks the question ratings before the overall rating and next-round expectation; the design puts the overall rating first.
- Two rated questions and two proposals; the design shows five plus a user-added question.

Remembers and AI & Capabilities have no matching design screen. They use the shipped settings pages unchanged. AI & Capabilities shows Local AI selected with the MiniCPM5 2B triage and Qwen3.5 4B primary pair; setup status and the capability selector both report Standard Hatch. No cloud provider or cloud model name is rendered, and this image has no opt-in caption in the README or release notes.

Regenerated screen notes:

- `pipeline.png` shows the existing 1440 px overlap between the "Ready to review" status text and the "Generate CV pack" action; the previous 1600 px image showed the same overlap.
- `applications.png` is captured without full-page horizontal expansion so the image stays 1440 px wide; the shipped Kanban board scrolls horizontally at this width.

## Commands and output

```text
$ cd frontend && HATCH_README_PREVIEW=1 npm run build
exit 0

$ HATCH_README_PREVIEW=1 npx next start -p 3107
(started on the spare port; no backend running)

$ cd frontend && npm run type-check
> jobpilot-frontend@0.20.0 type-check
> tsc --noEmit
exit 0

$ cd frontend && npm run lint
> eslint src e2e --ext .ts,.tsx
✖ 1 problem (0 errors, 1 warning)
exit 0

$ cd frontend && TZ=UTC npx vitest run
Test Files  122 passed (122)
     Tests  770 passed (770)
exit 0

$ HATCH_README_PREVIEW=1 PLAYWRIGHT_BASE_URL=http://localhost:3107 \
    npx playwright test e2e/readme-screenshots.spec.ts --project=readme-screenshots
Running 13 tests using 1 worker
13 passed (15.4s)

$ python scripts/check_docs.py
Documentation validation passed.
exit 0

$ python scripts/check_readme_contract.py
README contract passed.
exit 0

$ git diff --check
clean, exit 0
```

The lint warning is the pre-existing `react-hooks/exhaustive-deps` warning in `src/components/coach/AnswerTimer.tsx`; no new warning was added.

## API and CSP record

- Unmatched API record: empty for all 13 tests. Each test asserted `expect(unmatched).toEqual([])`, so no request reached an unmocked API path and no real backend data could appear.
- CSP violations: 0 for all 13 tests. Each test asserted `expect(violations).toEqual([])` on console messages containing `Content Security Policy`.
- No backend was running; the Playwright run used only port 3107. Ports 3000, 8000, 8080, 8081, 8082 and 8090 were not used. `e2e/api-flows.spec.ts` was not run.

## Release-notes section

`docs/releases/v0.20.0.md` now has the Screenshots section with the readiness, brief, debrief, remembers and AI images, using paths relative to `docs/releases/`. Every image except AI & Capabilities has the caption `Opt-in, off by default.`

## Privacy

All names, companies, roles, dates and answers are invented fixtures in `frontend/src/demo/screenshotFixtures.ts`. No real personal name, address, employer, email, file path, URL with a user name, API key or model path appears in the images. Every image was inspected. The job URL in the fixtures is not rendered on the captured screens.

## Not run / known limits

- Repair cycle 1 is committed locally; the owner must approve the push.
- R3 is not started.

## Ready for review

Yes, after the owner approves the push and CI is green.
