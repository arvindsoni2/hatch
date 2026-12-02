# R2 evidence — README and release screenshots for 0.20.0

Task / spec sections / ACs: R2, §2, §4 (Q6), §10, §11–§14. Base: `8d0c42c2e200b41adaea53f68a20cdd76ecf6767` (`origin/main`). Branch: `refresh/r2-screenshots`.

OpenCode version · model ID · effort · switches: OpenCode `2.4.2`; model `opencode-go/deepseek-v4.1-flash`; harness-managed effort; no model switch.

No protected spec or plan was edited or staged. No product component, product page, API client, `playwright.config.ts`, middleware or `docs/visual-evidence/coach-phase2-design/` file changed. No backend was running. No `data/`, `.env*`, `${HATCH_HOME}`, real CV or transcript content was read.

R1 follow-up PR #131 was still open at this base, so `docs/releases/v0.20.0.md` was not edited. The proposed Screenshots section is recorded below instead.

## Files changed

- `frontend/e2e/readme-screenshots.spec.ts` — release-date clock, fixed viewports, theme init, API allow-list recorder, CSP listener, Phase 2 captures and 20 KB checks.
- `frontend/src/demo/screenshotFixtures.ts` (new) — fictional readiness, brief, debrief, memory, provider and model-tier data.
- `frontend/src/app/readme-preview/[screen]/page.tsx` — two preview entries that render the real `InterviewBrief` and `DebriefForm` components; no product page changed.
- `docs/visual-evidence/readme/*.png` — six regenerated images and seven new images.
- `README.md` — one Interview readiness block; six existing image blocks kept.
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
| `onboarding.png` | `/readme-preview/onboarding` | 1440x1000 | dark | 61.7 | regenerated, unchanged composition |
| `today-ready.png` | `/readme-preview/today-ready` | 1440x1000 | dark | 127.9 | regenerated, unchanged composition |
| `pipeline.png` | `/readme-preview/pipeline` | 1440x1000 | dark | 106.4 | regenerated, unchanged composition |
| `applications.png` | `/readme-preview/applications` | 1440x1000 | dark | 82.1 | regenerated, unchanged composition |
| `cv-studio.png` | `/readme-preview/cv-studio` | 1440x1000 | dark | 77.7 | regenerated, unchanged composition |
| `interview-prep.png` | `/readme-preview/interview-prep` | 1440x1000 | dark | 104.9 | regenerated, unchanged composition |
| `readiness-dark.png` | `/coach/readiness` | 1440x1000 | dark | 180.7 | `readiness-dark.png` |
| `readiness-light.png` | `/coach/readiness` | 1440x1000 | light | 178.7 | `readiness-light.png` |
| `readiness-phone-dark.png` | `/coach/readiness` | 390x844 | dark | 47.2 | `readiness-phone-dark.png` |
| `interview-brief.png` | `/readme-preview/interview-brief` | 1440x1000 | dark | 166.7 | `brief-dark.png` |
| `debrief-saved.png` | `/readme-preview/debrief-saved` | 1440x1000 | dark | 139.3 | `debrief-saved-dark.png` |
| `what-hatch-remembers.png` | `/settings/privacy/remembers` | 1440x1000 | dark | 123.8 | no reference screen |
| `ai-capabilities.png` | `/settings/ai` | 1440x1000 | dark | 136.0 | no reference screen |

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

Remembers and AI & Capabilities have no matching design screen. They use the shipped settings pages unchanged. The capability selector displays the shipped "Standard Hatch" radio and Advanced capabilities entry even though setup status reports Full capabilities.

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
13 passed (14.5s)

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

## Proposed release-notes section (not applied)

`docs/releases/v0.20.0.md` was left untouched because PR #131 was still open. When it merges, add this section, using paths relative to `docs/releases/`:

```markdown
## Screenshots

The readiness views are opt-in and off by default.

![Hatch Interview readiness screen in dark mode](../visual-evidence/readme/readiness-dark.png)

*Opt-in, off by default.*

![Hatch Interview readiness screen in light mode](../visual-evidence/readme/readiness-light.png)

*Opt-in, off by default.*

![Hatch Interview readiness screen on a phone](../visual-evidence/readme/readiness-phone-dark.png)

*Opt-in, off by default.*

![Hatch pre-interview brief](../visual-evidence/readme/interview-brief.png)

*Opt-in, off by default.*

![Hatch saved interview debrief](../visual-evidence/readme/debrief-saved.png)

*Opt-in, off by default.*

![Hatch What Hatch remembers privacy screen](../visual-evidence/readme/what-hatch-remembers.png)

*Opt-in, off by default.*

![Hatch AI and Capabilities settings](../visual-evidence/readme/ai-capabilities.png)

*Opt-in, off by default.*
```

## Privacy

All names, companies, roles, dates and answers are invented fixtures in `frontend/src/demo/screenshotFixtures.ts`. No real personal name, address, employer, email, file path, URL with a user name, API key or model path appears in the images. Every image was inspected. The job URL in the fixtures is not rendered on the captured screens.

## Not run / known limits

- No push, PR or CI run yet; the owner must approve the push.
- R3 is not started.
- The 0.20.0 release notes do not contain the Screenshots section until PR #131 merges; the proposed markdown is above.

## Ready for review

Yes, after the owner approves the push and CI is green.
