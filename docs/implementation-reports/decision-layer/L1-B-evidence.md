# L1-B evidence — rate and location from rules on every scoring path

Task / spec sections / ACs: L1-B in `docs/implementation-specs/active/2026-11-30-local-only-hatch.md` §10 (owner update of 12 December 2026: stored-first on every path, `semantic_scorer.py` added to the file list, locale `scoring_context` removal accepted), with DL4 (§2.2) and the boundaries in §12/§13.

Baseline SHA → head SHA: `8ef88fc19ecc369d829a11474ac6b75ffe48858a` (origin/main, fetched) → this branch, `decision/l1-b-rules-rate-location`, two commits:

1. `d63a2f5` `feat(scoring): take rate and location from rules on every scoring path`
2. `fix(scoring): use stored-first rate and location on the local and semantic paths` (on top; the feat commit was not rewritten)

OpenCode version · model ID · effort · switches (with reasons): harness-reported `opencode/deepseek-v4.1-flash`; no model switch.

Claude Code RED commit: not applicable (L1-B is not a high-assurance task). No protected test or protected document was edited. Agent one's L1-A files (`services/job_classifier.py`, models, routers, `schemas/job.py`, migrations) were not touched.

## Reviewer pre-check at 8ef88fc

Confirmed exactly as given:

- `backend/app/agents/tools/local_scorer.py:238` `_rate_match(jd_lower, profile)` and `:269` `_location_match(jd_lower, profile)`.
- `backend/app/agents/tools/scoring_contract.py:137-138` (detailed prompt) and `:176-178` (judge prompt) ask the model for `rate_match` and `location_match`.
- `backend/app/agents/scorer_agent.py` takes rate/location from model output at `:279-280` (runtime projection), `:426-427` (semantic wrapper), `:765-766` (judge path) and `:903-904` (LLM path), and from the local scorer at `:937-938`.

## Owner finding fixed in the second commit

The feat commit made stored-first rate/location apply only to the LLM and judge assemblies. `score_locally` and `semantic_scorer` still extracted the rate from the advert text, so a job whose stored `rate_min`/`rate_max` differed from its text got different `rate_match` values on the local, semantic and LLM paths. The owner decided on 12 December 2026 that stored-first applies on every path; the fix makes `score_locally` and `semantic_scorer` call `rule_rate_location(job, profile)` and deletes the `_rate_match`/`_location_match` aliases (no other caller after the change; checked with ripgrep over `backend/`).

The locale `scoring_context` guidance stays out of the prompts; legal fit returns later in L1-E, which this task did not start.

## Files changed

Feat commit:

- `backend/app/agents/tools/local_scorer.py` — `_rate_match`/`_location_match` made public with unchanged rules; new `rule_rate_location(job, profile)` prefers stored `rate_min`/`rate_max` and otherwise uses text exactly as before.
- `backend/app/agents/tools/scoring_contract.py` — model `rate_match`/`location_match` stay in the schema but are optional and ignored when rule values are supplied; `_normalise_score_result` derives `overall_score` from the rule values and configured weights; detailed and judge prompts no longer request rate or location (the location-only locale guidance was removed).
- `backend/app/agents/scorer_agent.py` — both LLM/judge score assemblies pass rule values into normalisation.
- `backend/app/runtime_bindings/migration/scoring.py` — the LLM path passes rule values; the weighted-sum validator is extracted as `validate_job_score` and used by `compute`.
- `backend/tests/test_agents/test_l1b_rate_location_rules.py` (new) — the five named tests plus local, semantic and public-rule goldens.
- `backend/tests/fixtures/l1b_rate_location_cases.json` (new) — committed synthetic calibration set (no real data).
- `backend/tests/l1b_calibration_report.py` (new) — prints local, semantic and LLM shortlist counts; detects whether the tree supports rule overrides so it runs on base and head.
- `backend/tests/runtime/test_job_score_agent_integration.py`, `backend/tests/runtime/test_job_score_event_readers.py` — LLM-path expectations updated where rule rate/location replaced the model values.

Fix commit:

- `backend/app/agents/tools/local_scorer.py` — `score_locally` calls `rule_rate_location`; aliases deleted.
- `backend/app/agents/tools/semantic_scorer.py` — import and rate/location call site only; `rule_rate_location(job, profile)` replaces the text-only calls. No other line changed.
- `backend/tests/test_agents/test_l1b_rate_location_rules.py` — `test_rate_and_location_rules_identical_across_paths` now includes a job whose stored rate disagrees with the text; local goldens are restricted to jobs with no stored rate or a stored rate the text also gives; `strong-02`, `poor-02` and `stored-overrides-text-01` are excluded from the golden because their stored rates are not in the text.
- `backend/tests/fixtures/l1b_rate_location_cases.json` — added `stored-overrides-text-01` (text says GBP 2000/day, stored fields say GBP 600/day).
- `backend/tests/l1b_calibration_report.py` — semantic counts added.
- `backend/tests/runtime/test_job_score_benchmark.py` — R2 cases keep their own advertised pay: the test no longer injects the support helper's synthetic stored £650 rate on top of each case's text.
- `backend/tests/runtime/test_job_score_task.py`, `test_job_score_restart.py`, `test_job_score_agent_integration.py` — local expectations `0.89 -> 0.95` because the fixture job's stored 650 now scores 0.9 on the local path instead of the neutral 0.6 the old text-only rule gave.
- `docs/implementation-reports/decision-layer/L1-B-evidence.md` — this report.

## RED

Feat commit command: `cd backend && python -m pytest -q --no-cov tests/test_agents/test_l1b_rate_location_rules.py` (Python 3.12 hatch venv).

Result: `5 failed, 11 passed`, exit 1. The five named tests fail; the local and semantic goldens pass because they guard unchanged behaviour.

```
FAILED ...::test_rate_and_location_rules_identical_across_paths
  ImportError: cannot import name 'rule_rate_location' from 'app.agents.tools.local_scorer'
FAILED ...::test_llm_path_ignores_model_rate_and_location
  assert 1.0 == 0.4   (persisted rate_match still the model's value)
FAILED ...::test_prompts_do_not_request_rate_or_location
  assert 'rate_match' not in 'PROMPT META...application.'   ('rate_match' is contained)
FAILED ...::test_runtime_score_validation_passes_with_rule_values
  ImportError: cannot import name 'validate_job_score' from 'app.runtime_bindings.migration.scoring'
FAILED ...::test_rate_and_location_public_rules_are_stable
  ImportError: cannot import name 'location_match' from 'app.agents.tools.local_scorer'
```

Fix commit: the extended `test_rate_and_location_rules_identical_across_paths` was run before the `score_locally`/`semantic_scorer` edits (the app files were stashed for the run, tests and fixture kept).

Result: `1 failed, 13 passed`, exit 1.

```
FAILED ...::test_rate_and_location_rules_identical_across_paths
  assert local.rate_match == rule_rate
  AssertionError: assert 0.7 == 0.9
  where 0.7 = LocalScoreResult(..., rate_match=0.7, location_match=0.3, ...).rate_match
  (text says GBP 400/day -> 0.7; stored rate_min/rate_max say 900 -> 0.9)
```

The same run fails at the semantic assertion when the local one is bypassed, because both paths still read the text.

## GREEN

Fix commit, focused L1-B files:

Command: `cd backend && python -m pytest -q --no-cov tests/test_agents/test_l1b_rate_location_rules.py tests/test_agents/test_scorer_agent.py tests/test_tools/test_local_scorer.py tests/test_tools/test_semantic_scorer.py tests/test_integration/test_scoring_calibration.py tests/security/test_prompt_injection_output.py`
Result: `57 passed` (exit 0).

Command: `cd backend && python -m pytest -q --no-cov tests/test_agents`
Result: `57 passed` (exit 0).

Command: `cd backend && python -m pytest -q --no-cov tests/runtime`
Result: `13 failed, 470 passed` (exit 1). All 13 failures are `tests/runtime/test_cv_tailor_lifecycle.py`; the same 13 fail at baseline `8ef88fc` (`13 failed, 4 passed` on that file alone) with `cv_tailor_withheld / capability_exception_ambiguous` and a missing Node/docx renderer. They are pre-existing environment failures, not caused by this change. Every job-score runtime test passes.

Command: `cd backend && python -m pytest -q --no-cov tests/security/test_prompt_injection_output.py`
Result: `3 passed` (exit 0).

`ruff check` on `app/agents/tools/local_scorer.py app/agents/tools/semantic_scorer.py tests/test_agents/test_l1b_rate_location_rules.py tests/l1b_calibration_report.py tests/runtime/test_job_score_benchmark.py tests/runtime/test_job_score_task.py tests/runtime/test_job_score_restart.py tests/runtime/test_job_score_agent_integration.py`: `All checks passed!` (exit 0).

Root: `python scripts/check_docs.py` → `Documentation validation passed.` (exit 0). `git diff --check` → exit 0.

## Shortlist counts on the synthetic calibration set

Set: `backend/tests/fixtures/l1b_rate_location_cases.json` — 11 synthetic jobs (strong, borderline, poor; daily/annual/undisclosed rates; stored-vs-text disagreement; remote/onsite/hybrid/other-country locations), shortlist threshold 0.75. The report drives the LLM assembly with a synthetic model that returns `rate_match = location_match = 1.0`, and the semantic path with a fixed cosine of 0.7 (the embedder is unavailable here). Expected shortlist labels: 7 of 11.

| Path | `8ef88fc` | `d63a2f5` (feat only) | Fix commit | Expected labels |
|---|---:|---:|---:|---:|
| Local (`score_locally`) | 6 | 6 | 7 | 7 |
| Semantic (`score_semantic`) | 4 | 4 | 7 | 7 |
| LLM assembly (model skill/experience, rules for rate/location) | 9 | 7 | 7 | 7 |

Every movement is the rate/location substitution:

- Local +1: `stored-overrides-text-01` moves from 0.687 to 0.787 and crosses the threshold. Its text says GBP 2000/day (rule 0.4) while the stored fields say 600 (rule 0.9). `strong-02` (0.902 -> 0.962) and `poor-02` (0.54 -> 0.60) also change but stay on the same side of the threshold.
- Semantic +3: the same stored-first rate lifts `strong-02` (0.725 -> 0.785), `stored-overrides-text-01` (0.685 -> 0.785) and `poor-02` (0.725 -> 0.785). The last is a false positive on this synthetic set: semantic scoring blends one cosine into both skill and experience, so the in-range stored rate carries a poor-fit case over 0.75. The count equals the expected 7 but the composition is 6 expected positives plus that false positive, and `no-rate-01` stays below the threshold at 0.725.
- LLM 9 -> 7 at the feat commit: `borderline-01` (pay undisclosed, model claimed rate 1.0) and `remote-mismatch-01` (remote preference against a hybrid advert, model claimed location 1.0) fall to 0.685 and 0.675. The fix commit does not change these values.

The R2 50-case conformance benchmark is unchanged: its cases carry their own pay text and no stored rate, so local scores and labels stay as before. The support-helper default stored £650 was overriding the case text and is no longer injected there.

## Regressions run

- `tests/runtime` full directory after the fix: `470 passed, 13 failed`; the 13 are the pre-existing CV-tailor failures above.
- `tests/test_agents`: `57 passed`.
- Focused L1-B/scorer/contract/calibration/security set: `57 passed`.
- Security contract: passed; hostile model rate/location is still clamped when no rule value is supplied, and control fields are still dropped.

## Model calls in tests

Fake. All tests use `MagicMock`/`AsyncMock` providers or the runtime test support stub; no live model or network call was made. No port 3000/8000/8080/8081/8082/8090 was used.

## Privacy / deletion / fencing evidence

No `data/`, `.env*`, `${HATCH_HOME}`, real CV or real advert was read. The calibration set is hand-written synthetic text ("Synthetic ...", `example.invalid` URLs). No new persistence field and no event payload field was added; the existing runtime payload still carries only scores and references.

## Migration

None. No schema change, no Alembic revision, no dependency change.

## Not run / known limits

- The semantic golden and the semantic count use patched `embed`/`cosine` because `sentence-transformers` is not installed in this environment; the real-model semantic tests skip as before. The semantic false positive on `poor-02` is a property of the fixed cosine plus the stored rate, not a measured embedding result.
- `ScoringWeights` defaults and `shortlist_threshold` were not changed.
- Pre-existing CV-tailor runtime failures (environment: docx renderer/Node and `capability_exception_ambiguous`) were not fixed; they are identical at baseline.
- Locale `scoring_context` legal fit is intentionally absent; L1-E owns it and was not started.

Ready for review: yes — the five named tests pass, local/semantic/LLM return the same rule values including when stored and text disagree, the runtime weighted-sum check passes with rule values, the goldens are restricted to unchanged inputs, and every shortlist movement is explained by the stored-first rate. Do not push; owner reviews and pushes.
