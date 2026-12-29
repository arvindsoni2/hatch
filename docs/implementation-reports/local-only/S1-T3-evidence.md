# S1-T3 evidence — rubrics, judge client and deterministic checks

Task / spec sections / ACs: S1 task 3, spec §5.1–§5.4, §5.6, §6 "S1: Bench harness" (reuse rules), §12, §13. Adds rubrics, an injected-completion judge and deterministic checks only.

Baseline SHA → head SHA: `64e3bfefe529c271cfe48c279c70dd7be5d8a71a` (origin/main) → branch `spike/s1-judge-checks`.

OpenCode version · model ID · effort · switches (with reasons): OpenCode v2.6.7; model ID `opencode-go/deepseek-v4.1-flash`; harness-managed effort; no model switch.

Claude Code RED commit (HA only) and untouched-tests check output: none; S1 task 3 is not stated as HA. Implementer wrote the new tests first. No existing test file was edited; `git status --short` showed only new `bench/` files and this report before commit.

## Files changed

- `bench/rubrics/jd_analysis.yaml` — 4-criterion rubric with score 1/3/5 anchors.
- `bench/rubrics/cv_tailoring.yaml` — 4-criterion rubric with score 1/3/5 anchors.
- `bench/rubrics/cover_letter.yaml` — 4-criterion rubric with score 1/3/5 anchors.
- `bench/rubrics/question_generation.yaml` — 4-criterion rubric with score 1/3/5 anchors.
- `bench/rubrics/answer_evaluation.yaml` — 4-criterion rubric with score 1/3/5 anchors.
- `bench/prompts/judge_system.md` — strict JSON output contract and required temperature 0 request setting.
- `bench/judge.py` — YAML rubric loader/validator, canonical rubric hash and injected-completion judge with one retry.
- `bench/checks.py` — Pydantic result models and deterministic schema, keyword, fabrication, pair, label and ranking checks.
- `bench/tests/test_rubrics.py` — committed rubric loading and bad-file loader cases.
- `bench/tests/test_judge.py` — fake completion callables covering valid, retry, malformed, out-of-range, overlong reason, Qwen guard and explicit model.
- `bench/tests/test_checks.py` — synthetic pass/fail cases for every check, including fabricated employer and `score_pair` pair checks.
- `docs/implementation-reports/local-only/S1-T3-evidence.md` — this report.

## RED: test names and failure output (short)

Tests were added before `bench/judge.py` and `bench/checks.py` existed:

```text
$ PYTHONPATH=backend /home/asoni/.venvs/hatch-p312/bin/python -m pytest -q --no-cov -p no:cacheprovider bench/tests
ERROR bench/tests/test_checks.py - ModuleNotFoundError: No module named 'bench.checks'
ERROR bench/tests/test_judge.py - ModuleNotFoundError: No module named 'bench.judge'
ERROR bench/tests/test_rubrics.py - ModuleNotFoundError: No module named 'bench.judge'
3 errors in 0.25s
```

## GREEN: commands, exit codes, counts

```text
$ PYTHONPATH=backend /home/asoni/.venvs/hatch-p312/bin/python -m pytest -q --no-cov -p no:cacheprovider bench/tests
26 passed in 0.85s
(exit 0; one pytest-asyncio deprecation warning about unset default fixture loop scope)

$ ruff check bench/
All checks passed!
(exit 0)

$ /home/asoni/.venvs/hatch-p312/bin/python scripts/check_docs.py
Documentation validation passed.
(exit 0)

$ git diff --check
(exit 0)
```

## Regressions run

None. No `backend/` or `frontend/` file changed; the bench tests are the focused suite. The module imports the production result models, `grounding_validator.validate`, `BenchmarkCase`, and `benchmarks.scoring.score_pair` without editing them.

## Model calls in tests: fake

All judge tests use in-process fake async completion callables. No HTTP client is built in `bench/judge.py`, no live judge/teacher call is made, no network call is made, and no port is contacted. Synthetic inline dictionaries only; no `data/`, `.env*` or `${HATCH_HOME}` read.

## Privacy / deletion / fencing evidence

No real CV, profile, transcript, `data/` file or environment key is read, written or sent. `bench/checks.py` constructs an in-memory `BenchmarkCase` with a synthetic loopback-only `ModelSpec` (`127.0.0.1:18080`) and never calls `load_case`, `runner.py`, `cli.py`, or any endpoint. `bench/judge.py` accepts only the injected completion callable and excludes any fabrication-check result from the judge prompt.

## Migration

Not applicable; no schema or database change.

## Not run / known limits / deviations

- `question_generation` has no top-level Pydantic result model, so `schema_valid(job, output, case=None)` requires `case` (`case_required` if missing) and calls production `question_generator._validate_questions(raw, expected_count, requirement_ids)` with `case.inputs.question_count` and the requirement ids. It is valid only when `gate_codes` is empty and accepted count equals `expected_count`; gate codes are returned in `errors`. The previous `QuestionPresentation` adapter was removed.
- `ats_keywords` accepts `overall_score` as an int or float from 0 to 100 (including fractional scores) and validates the list fields through `ATSScoreResult`.
- Judge model recording requires a non-empty `judge_model=` keyword or `.model` attribute; otherwise `judge()` raises `ValueError` (no `"unknown"` fallback). Qwen-family names are rejected with `ValueError`.
- Backend regression suite not run because no backend file changed.

Ready for review: yes — new files only, tests/ruff/docs/diff checks green; repair cycle 1 addressed the question_generation schema decision.

## Repair cycle 1

Reviewer decisions applied:

- `question_generation`: removed the `QuestionPresentation` adapter; `schema_valid` requires `case`, calls `app.services.question_generator._validate_questions` with `case.inputs.question_count` and requirement ids, rejects non-empty gate codes, and reports the gate codes in `errors`. Tests cover valid output, missing case, wrong count, unknown requirement id and bad category.
- `fabrication`: `FabricationCheckResult.fabricated` is `bool | None`; invalid CV or master CV inputs return `None` with `invalid_cv` / `invalid_master_cv` instead of `False`.
- `judge`: `judge_model` is required from the keyword or `.model` attribute; missing/empty raises `ValueError`; the Qwen-family guard remains.
- `ats_keywords`: accepts int/float `overall_score` from 0 to 100 (72.5 valid, 101 invalid) while keeping list-field validation.

```text
$ PATH=/home/asoni/.venvs/hatch-p312/bin:$PATH PYTHONPATH=backend python -m pytest -q --no-cov -p no:cacheprovider bench/tests
29 passed in 1.20s

$ PATH=/home/asoni/.venvs/hatch-p312/bin:$PATH ruff check --config backend/ruff.toml bench/
All checks passed!

$ PATH=/home/asoni/.venvs/hatch-p312/bin:$PATH python scripts/check_docs.py
Documentation validation passed.

$ git diff --check
(no output, exit 0)
```
