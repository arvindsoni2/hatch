# L1-B evidence — rate and location from rules on every scoring path

Task / spec sections / ACs: L1-B in `docs/implementation-specs/active/2026-11-30-local-only-hatch.md` §10, with DL4 (§2.2) and the boundaries in §12/§13.

Baseline SHA → head SHA: `8ef88fc19ecc369d829a11474ac6b75ffe48858a` (origin/main, fetched) → this branch, `decision/l1-b-rules-rate-location`, one commit: `feat(scoring): take rate and location from rules on every scoring path`.

OpenCode version · model ID · effort · switches (with reasons): harness-reported `opencode/deepseek-v4.1-flash`; no model switch.

Claude Code RED commit: not applicable (L1-B is not a high-assurance task). No protected test or protected document was edited. Agent one's L1-A files (`services/job_classifier.py`, models, routers, `schemas/job.py`, migrations) were not touched.

## Reviewer pre-check at 8ef88fc

Confirmed exactly as given:

- `backend/app/agents/tools/local_scorer.py:238` `_rate_match(jd_lower, profile)` and `:269` `_location_match(jd_lower, profile)`.
- `backend/app/agents/tools/scoring_contract.py:137-138` (detailed prompt) and `:176-178` (judge prompt) ask the model for `rate_match` and `location_match`.
- `backend/app/agents/scorer_agent.py` takes rate/location from model output at `:279-280` (runtime projection), `:426-427` (semantic wrapper), `:765-766` (judge path) and `:903-904` (LLM path), and from the local scorer at `:937-938`.

## Files changed

- `backend/app/agents/tools/local_scorer.py` — `_rate_match`/`_location_match` made public with unchanged rules; new `rule_rate_location(job, profile)` prefers stored `rate_min`/`rate_max` and otherwise uses text exactly as before; private aliases kept for `semantic_scorer`.
- `backend/app/agents/tools/scoring_contract.py` — model `rate_match`/`location_match` stay in the schema but are optional and ignored when rule values are supplied; `_normalise_score_result` derives `overall_score` from the rule values and configured weights; detailed and judge prompts no longer request rate or location (and the location-only locale guidance was removed).
- `backend/app/agents/scorer_agent.py` — both LLM/judge score assemblies pass rule values into normalisation.
- `backend/app/runtime_bindings/migration/scoring.py` — the LLM path passes rule values; the weighted-sum validator is extracted as `validate_job_score` and used by `compute`.
- `backend/tests/test_agents/test_l1b_rate_location_rules.py` (new) — the five named tests plus local, semantic and public-rule goldens.
- `backend/tests/fixtures/l1b_rate_location_cases.json` (new) — committed synthetic calibration set (10 cases, no real data).
- `backend/tests/l1b_calibration_report.py` (new) — prints local and LLM shortlist counts; detects whether the tree supports rule overrides so it runs on base and head.
- `backend/tests/runtime/test_job_score_agent_integration.py`, `backend/tests/runtime/test_job_score_event_readers.py` — expectations updated where the LLM path now uses rule rate/location (`0.9 -> 0.915`, `0.8 -> 0.85`; components asserted separately).
- `docs/implementation-reports/decision-layer/L1-B-evidence.md` — this report.

## RED

Command: `cd backend && python -m pytest -q --no-cov tests/test_agents/test_l1b_rate_location_rules.py` (Python 3.12 hatch venv).

Result: `5 failed, 11 passed`, exit 1. The five named tests fail; the local (10 parameterised cases) and semantic goldens pass because they guard unchanged behaviour.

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

## GREEN

Command: `cd backend && python -m pytest -q --no-cov tests/test_agents/test_l1b_rate_location_rules.py`
Result: `16 passed` (exit 0).

Command: `cd backend && python -m pytest -q --no-cov tests/test_agents/test_l1b_rate_location_rules.py tests/test_agents/test_scorer_agent.py tests/test_tools/test_local_scorer.py tests/test_tools/test_semantic_scorer.py tests/test_integration/test_scoring_calibration.py tests/security/test_prompt_injection_output.py tests/runtime`
Result: `13 failed, 529 passed` (exit 1). All 13 failures are `tests/runtime/test_cv_tailor_lifecycle.py`, and the same 13 fail at baseline `8ef88fc` (`13 failed, 4 passed` on that file alone) with `cv_tailor_withheld / capability_exception_ambiguous` and a missing Node/docx renderer. They are pre-existing environment failures, not caused by this change. Every job-score runtime test passes.

Command: `cd backend && python -m pytest -q --no-cov tests/test_agents tests/test_tools tests/test_integration tests/test_routers tests/test_services`
Result: `2155 passed` (exit 0).

`ruff check` on `app/agents/tools/local_scorer.py app/agents/tools/scoring_contract.py app/agents/scorer_agent.py app/runtime_bindings/migration/scoring.py tests/test_agents/test_l1b_rate_location_rules.py tests/l1b_calibration_report.py`: `All checks passed!` (exit 0).

Root: `python scripts/check_docs.py` → `Documentation validation passed.` (exit 0). `git diff --check` → exit 0.

## Shortlist counts on the synthetic calibration set

Set: `backend/tests/fixtures/l1b_rate_location_cases.json` — 10 synthetic jobs (strong, borderline, poor; daily/annual/undisclosed rates; remote/onsite/hybrid/other-country locations), shortlist threshold 0.75. The report also drives the LLM assembly with a synthetic model that returns `rate_match = location_match = 1.0`, exercising the overstatement the change removes.

| Path | Before (`8ef88fc`) | After (branch) | Expected labels |
|---|---:|---:|---:|
| AI mode None / local (`score_locally`) | 6 | 6 | 6 |
| LLM assembly (model skill/experience, rules for rate/location) | 8 | 6 | 6 |

The two LLM-path false positives before the change are `borderline-01` (pay undisclosed, model claimed rate 1.0) and `remote-mismatch-01` (remote preference against a hybrid advert, model claimed location 1.0). After the change they score 0.685 and 0.675, below the 0.75 threshold. Local and semantic values are unchanged; the movement is exactly the rate/location substitution and no other cohort moved.

## Regressions run

- `tests/runtime` full directory: `470 passed, 13 failed`; the 13 are the pre-existing CV-tailor failures above.
- `tests/test_agents`, `tests/test_tools`, `tests/test_integration`, `tests/test_routers`, `tests/test_services`: `2155 passed`.
- Security contract (`tests/security/test_prompt_injection_output.py`): passed; hostile model rate/location is still clamped when no rule value is supplied, and control fields are still dropped.

## Model calls in tests

Fake. All tests use `MagicMock`/`AsyncMock` providers or the runtime test support stub; no live model or network call was made. No port 3000/8000/8080/8081/8082/8090 was used.

## Privacy / deletion / fencing evidence

No `data/`, `.env*`, `${HATCH_HOME}`, real CV or real advert was read. The calibration set is hand-written synthetic text ("Synthetic ...", `example.invalid` URLs). No new persistence field and no event payload field was added; the existing runtime payload still carries only scores and references.

## Migration

None. No schema change, no Alembic revision, no dependency change.

## Not run / known limits

- The semantic golden patches `embed`/`cosine` because `sentence-transformers` is not installed in this environment; the semantic rules themselves are unchanged and the real-model semantic tests skip as before.
- The local path intentionally keeps text extraction, so a job whose structured `rate_min`/`rate_max` disagree with its advert text can differ between the local pre-score and the final LLM score. The active spec requires local and semantic output to stay unchanged; the LLM paths receive the stored-first values. Hybrid selection still uses the local/semantic pre-score.
- `ScoringWeights` defaults and `shortlist_threshold` were not changed.
- Pre-existing CV-tailor runtime failures (environment: docx renderer/Node and `capability_exception_ambiguous`) were not fixed; they are identical at baseline.

Ready for review: yes — all five named tests plus the golden tests pass, the runtime weighted-sum check passes with rule values, local/semantic goldens are unchanged, and shortlist movement is explained by the rule substitution. Do not push; owner reviews and pushes.
