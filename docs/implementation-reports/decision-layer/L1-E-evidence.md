# L1-E evidence — legal fit from rules

Task / spec sections / ACs: L1-E in `docs/implementation-specs/active/2026-11-30-local-only-hatch.md` §10, including the owner-confirmed paragraph dated **18 December 2026**, plus §12 boundaries and §13 stop conditions.

Baseline SHA → head SHA: `e2b8ea25d284ac35dcafef93fba1aae527b121e4` (`origin/main`, fetched) → this implementation commit on `decision/l1-e-legal-fit` (parent merge `927957161c21dc86cbd50b42f7e0b0b595e9b09d` merges `origin/main` into the branch without rebase). The RED commit `67b7a40` remains an ancestor of HEAD; the proposal commit `5c52ecc` is also in history.

OpenCode version · model ID · effort · switches (with reasons): harness-reported `opencode/deepseek-v4.1-flash`; no model switch.

Protected files: `backend/tests/test_agents/test_l1e_legal_fit.py` was not edited. `git diff --exit-code 5c52ecc -- backend/tests/test_agents/test_l1e_legal_fit.py` produced no diff; `git hash-object` matches the proposal commit's blob (`e88c72d4289bfac8d013d2e4bdcb7a3c1d86fe09`). No protected test or protected document was edited.

No locale schema check or other caller of `scoring_context` / `get_scoring_context` existed: a grep over `backend/`, `frontend/`, `scripts/` and `tests/` returned no schema check and no caller outside the deleted function/keys.

## Files changed

- `backend/app/agents/tools/local_scorer.py` — added `legal_fit(job, profile) -> float | None` and module-level caps, ranks and compiled patterns; `rule_rate_location` now returns `min(location_match, cap)` when the cap is not `None`. All scoring paths (local, semantic, LLM/judge) already call `rule_rate_location`, so they receive the same legal-adjusted location.
- `backend/app/services/locale_service.py` — deleted `get_scoring_context`.
- `locales/uk.yaml`, `locales/us.yaml`, `locales/de.yaml`, `locales/in.yaml`, `locales/_template.yaml` — removed `scoring_context` and its template comment; `ae.yaml` and `ie.yaml` unchanged.
- `backend/tests/fixtures/l1e_legal_fit_cases.json` (new) — eight synthetic shortlist cases, one per spec row.
- `backend/tests/l1e_calibration_report.py` (new) — prints local, semantic and LLM shortlist counts and per-case scores; runs on the baseline tree (no `legal_fit`) and the implementation tree.
- `backend/tests/test_agents/test_l1e_legal_fit_edges.py` (new) — small synthetic checks for the sponsor-verb regex, sentence-scoped negation guard and highest-matched-clearance rule.
- `docs/implementation-reports/decision-layer/L1-E-evidence.md` — this report.

## Confirmed rules implemented

Confirmed by the owner on 18 December 2026:

- `legal_fit` returns a cap; `location_match = min(L1-B location, cap)`; lowest cap wins when several rows apply; `None` means no adjustment.
- Caps: uk IR35 conflict 0.5; uk sponsorship 0; us sponsorship 0; us clearance gap 0.25; de permit 0; de language (candidate `none`/`basic`, advert B2+) 0.5; in immediate joiner (candidate `60_days`/`90_days`) 0.5; in working pattern mismatch 0.5.
- Neutral: uk `ir35_preference=any`; de language `conversational`/`professional`/`native`; in notice `immediate`/`15_days`/`30_days`; `ae` and `ie`.
- Sponsor-verb regex exactly: `\b(?:unable\s+to|cannot|can't|will\s+not|won't|do\s+not|don't)\s+sponsor\b`.
- A text match is ignored when the same sentence (sentences split on `.`, `!`, `?` and newlines) contains `not required`, `not necessary`, `not needed`, `no need`, `optional`, `a plus`, `an advantage`, `nice to have` or `desirable`.
- The required clearance is the highest level matched (`none=0`, `public_trust=1`, `secret=2`, `top_secret=3`).
- `scoring_context` removed from `uk`, `us`, `de`, `in` and `_template.yaml` (including its comment); `get_scoring_context` deleted.

Verification grep after the change:

```
$ grep -rn "scoring_context\|get_scoring_context" backend/app locales
(no output; exit 1)
$ grep -rn "scoring_context\|get_scoring_context" backend/tests frontend/src scripts tests
(no output; exit 1)
```

## RED

Baseline `e2b8ea2` with the untouched RED test file copied into a temporary baseline worktree (implementation absent):

Command: `cd backend && python -m pytest -q --no-cov tests/test_agents/test_l1e_legal_fit.py` (venv from `backend/requirements-dev.txt`)

Result: `10 failed in 0.63s` (exit 1). Every failure is the missing public function:

```text
ImportError: cannot import name 'legal_fit' from 'app.agents.tools.local_scorer'
```

The ten failing tests are the eight row tests plus `test_legal_fit_identical_across_paths` and `test_legal_fit_neutral_without_preferences`.

## GREEN

Command: `cd backend && python -m pytest -q --no-cov tests/test_agents/test_l1e_legal_fit.py tests/test_agents/test_l1e_legal_fit_edges.py`

Result: `19 passed in 6.54s` (exit 0).

Full requested check:

Command: `cd backend && python -m pytest -q --no-cov tests/test_agents/test_l1e_legal_fit.py tests/test_agents tests/runtime tests/test_services`

Result: `1988 passed, 1 skipped in 404.04s (0:06:44)` (exit 0). The ignored `backend/app/templates/node_modules` was symlinked from the main checkout for the runtime tests and removed afterwards.

Other checks:

- `ruff check backend/app/agents/tools/local_scorer.py backend/app/services/locale_service.py backend/tests/test_agents/test_l1e_legal_fit_edges.py backend/tests/l1e_calibration_report.py` → `All checks passed!` (exit 0).
- `cd backend && alembic heads` → `e90adf0b2043 (head)` (one head; no migration expected).
- `git diff --check` → exit 0.
- `python scripts/check_docs.py` → `Documentation validation passed.` (exit 0).

## Shortlist counts before/after

Set: `backend/tests/fixtures/l1e_legal_fit_cases.json` — eight synthetic jobs, one per spec table row, shortlist threshold 0.75. The report uses the tree's own local, semantic and LLM-assembly code; the semantic path uses a patched fixed cosine of 0.7, and the LLM path uses synthetic model `skill_match=0.62`, `experience_match=0.7` with rule rate/location applied through `_normalise_score_result`.

Commands (run from `backend/` with `PYTHONPATH=.`):

- Baseline `origin/main` (`e2b8ea2`): `python tests/l1e_calibration_report.py` → `legal_fit_available: false`
- Branch: `python tests/l1e_calibration_report.py` → `legal_fit_available: true`

| Path | `origin/main` before (`e2b8ea2`) | Branch after | Expected after |
|---|---:|---:|---:|
| Local (`score_locally`) | 8 | 0 | 0 |
| Semantic (`score_semantic`) | 8 | 0 | 0 |
| LLM assembly | 8 | 0 | 0 |

Per-case scores (before → after):

| Case | Cap | Local | Semantic | LLM |
|---|---:|---:|---:|---:|
| `uk-ir35-conflict-01` | 0.5 | 0.775 → 0.700 | 0.785 → 0.710 | 0.757 → 0.682 |
| `uk-sponsorship-unavailable-01` | 0.0 | 0.775 → 0.625 | 0.785 → 0.635 | 0.757 → 0.607 |
| `us-sponsorship-unavailable-01` | 0.0 | 0.775 → 0.625 | 0.785 → 0.635 | 0.757 → 0.607 |
| `us-clearance-secret-gap-01` | 0.25 | 0.775 → 0.662 | 0.785 → 0.672 | 0.757 → 0.644 |
| `de-work-permit-required-01` | 0.0 | 0.775 → 0.625 | 0.785 → 0.635 | 0.757 → 0.607 |
| `de-language-b2-01` | 0.5 | 0.775 → 0.700 | 0.785 → 0.710 | 0.757 → 0.682 |
| `in-immediate-joiner-01` | 0.5 | 0.775 → 0.700 | 0.785 → 0.710 | 0.757 → 0.682 |
| `in-work-pattern-mismatch-01` | 0.5 | 0.775 → 0.700 | 0.785 → 0.710 | 0.757 → 0.682 |

Every move is the legal cap lowering `location_match` from 1.0 to the cap and therefore lowering `overall_score` by `0.15 × (1 − cap)`: cap 0.5 removes 0.075, cap 0.25 removes 0.1125, cap 0.0 removes 0.150. Baseline scores (`local 0.775`, `semantic 0.785`, `LLM 0.757`) were built just above the 0.75 threshold; each after-score is below 0.75 on all three paths. No other component changed, so every one of the 24 shortlist movements (8 cases × 3 paths) is the confirmed legal rule firing.

## Existing expected scores

None changed. The full requested suites passed with `1988 passed, 1 skipped`; jobs with empty `compensation.legal_preferences` or no matching job signal return `None` and keep the L1-B score. Locales `ae` and `ie` remain unchanged.

## Migration / dependencies / privacy

- Migration: none. `ScoringWeights` defaults and `shortlist_threshold` unchanged; no new dependency.
- Synthetic data only (`example.invalid` URLs and synthetic descriptions); no `data/`, `.env*`, `${HATCH_HOME}`, real CV, transcript or recording was read. No port 3000/8000/8080/8081/8082/8090 was used.
- Model calls in tests: fake/patched only.

## Not run / known limits

- Semantic counts use a patched `embed`/`cosine` (fixed 0.7) because the report does not load the sentence-transformer model; this matches the L1-B calibration method.
- The sentence splitter is intentionally simple (`[.!?\n]+`), as confirmed; abbreviations split sentences but the specified patterns and guard remain sentence-scoped.
- `docs/implementation-specs/active/` is untracked in the main checkout and was read from there; it was not added to this branch.

Ready for review: yes. Do not push; owner reviews and pushes.
