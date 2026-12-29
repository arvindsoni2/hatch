# S1-T2 evidence — synthetic case generator

Task / spec sections / ACs: S1 task 2; spec §2.1 LO9–LO12, §5.4, §5.5, §5.6, §6 "S1: Bench harness" and "OpenCode Go roles", §12, §13.

Baseline SHA → head SHA: `64e3bfefe529c271cfe48c279c70dd7be5d8a71a` (`origin/main`) → this branch's single commit `feat(bench): synthetic case generator` on `spike/s1-gen-cases`.

OpenCode version · model ID · effort · switches (with reasons): implementation harness `opencode` v2.6.7; model ID `deepseek-v4.1-flash` (DeepSeek V4.1 Flash 1214); effort not exposed; no model switch. Teacher generation used OpenCode Go model id `kimi-k3.1-pro` over its OpenAI-compatible endpoint, not the implementation harness model.

Claude Code RED commit (HA only) and untouched-tests check output: not applicable (S1-T2 is not high-assurance). No protected tests or protected documents were edited.

## Files changed

- `bench/case_schema.py` — strict Case/Provenance schema, per-job expected-answer models, exact prompt-variable checks, verbatim keyword/topic checks, JSONL load/write helpers.
- `bench/gen_cases.py` — deterministic 20-case blueprints per job, production prompt-variable assembly, teacher prompts, known-answer construction checks, retry/caching CLI.
- `bench/remote_client.py` — async OpenAI-compatible chat-completions client; API key read from a named environment variable, redacted from repr and error messages.
- `bench/ports.py` — student endpoint guard rejecting missing/blocked ports and non-loopback hosts.
- `bench/requirements.txt` — no bench-only packages beyond `backend/requirements.txt` yet.
- `bench/prompts/teacher_triage.md`, `teacher_jd_analysis.md`, `teacher_ats_keywords.md`, `teacher_fit.md`, `teacher_cv_tailoring.md`, `teacher_cover_letter.md`, `teacher_question_generation.md`, `teacher_answer_evaluation.md` — synthetic-data teacher prompts written from scratch.
- `bench/cases/triage.jsonl`, `jd_analysis.jsonl`, `ats_keywords.jsonl`, `fit.jsonl`, `cv_tailoring.jsonl`, `cover_letter.jsonl`, `question_generation.jsonl`, `answer_evaluation.jsonl` — 20 cached cases per job (160 total).
- `bench/cases/candidates/cand-technology.json`, `cand-healthcare.json`, `cand-finance.json`, `cand-construction.json`, `cand-energy.json`, `cand-education.json`, `cand-retail.json`, `cand-logistics.json`, `cand-public.json`, `cand-manufacturing.json` — synthetic master CVs in cv_parser shape plus search preferences.
- `bench/tests/test_case_schema.py` — schema good/bad rows, provenance, exact input keys, per-job expected checks.
- `bench/tests/test_gen_cases.py` — fake-teacher generation, caching/force/hash invalidation, verbatim and balance checks, retry reporting, dry-run, candidate coverage.
- `bench/tests/test_remote_client.py` — MockTransport request/response, missing key, redacted errors, bad response shapes.
- `bench/tests/test_ports.py` — allowed loopback ports, blocked ports, non-loopback and missing-port rejection.
- `docs/implementation-reports/local-only/S1-T2-evidence.md` — this report.

## RED

No separate RED commit: tests and implementation landed together for this non-HA spike task. Initial local run exposed 6 test failures while wiring the generator (missing `candidate_id` on `ats_keywords` slots, JSON tuple/list round-trip on writing inputs, dry-run slot marker); all were fixed before the final run below.

## GREEN

Focused suite:

```text
$ PATH=/home/asoni/.venvs/hatch-p312/bin:$PATH PYTHONPATH=backend python -m pytest -q --no-cov -p no:cacheprovider bench/tests
51 passed in 0.95s
```

Lint and repository checks:

```text
$ ruff check bench/
All checks passed!

$ python scripts/check_docs.py
Documentation validation passed.

$ git diff --check
(no output, exit 0)
```

## Real generator run

- Endpoint host: `opencode.ai`; base URL `https://opencode.ai/inference/go/openai/v1` (OpenAI-compatible chat-completions).
- Model id: `kimi-k3.1-pro` (Kimi K3.1 Pro). Checked on 2026-12-29: present in the Go model list, `open_weights: true`, Go privacy terms `training: false`, `zdr: true`; API key supplied only via the `OPENCODE_GO_API_KEY` environment variable and never printed, logged, stored in results or written to a file.
- First job run (`jd_analysis`): 20 generated, 0 skipped, 0 retried, 20 attempts, 0 errors.
- Full run: `triage`, `ats_keywords`, `fit`, `cv_tailoring`, `cover_letter`, `question_generation`, `answer_evaluation` each generated 20 (`attempts=20, retried=0, errors=0`); `jd_analysis` skipped 20 cached cases (`attempts=0`).
- Total case counts: 8 jobs × 20 = 160 cases; every job has 10 industries and 10 `uk` / 10 `us` locales; triage labels 10 relevant / 10 not_relevant; fit labels 10 good / 10 poor; candidates 10 files.
- Regeneration counts: initial runs had 0 retried cases and 0 errors. After aligning `cv_tailoring` expected-fact role order with the production relevance-ordered master-CV view, `cv_tailoring` was force-regenerated once: 20 generated, 0 retried, 0 errors. A cache-only rerun printed `generated=0 skipped=20 ... attempts=0 errors=0` for every job with a missing key, confirming no network call on cache hits.

## Regressions run

- Full `bench/tests` suite: 51 passed.
- Real case files revalidated with `load_cases` and `derive_expected_facts`; all 160 rows valid, prompt hashes match, keyword/topic/label invariants hold.

## Model calls in tests

- Fake only: `httpx.MockTransport` for the remote client and an in-memory fake teacher for generator tests. No test makes a network call.
- Live calls only in the generator runs recorded above (160 initial cases + 20 forced `cv_tailoring` refresh = 180 teacher requests).

## Privacy / deletion / fencing evidence

- All candidates, companies, job adverts, questions and answers are synthetic and invented; no `profile.yaml`, master CV, `data/`, `.env*`, `${HATCH_HOME}` or real document was read or included.
- Teacher prompts are committed from scratch under `bench/prompts/` and contain no real documents; provenance records only model id, relative prompt path, prompt SHA-256 and UTC timestamp.
- API key value is absent from reprs, raised errors, logs, case rows and provenance; HTTP errors redact the key before raising.
- `bench/ports.py` rejects ports 3000, 8000, 8080, 8081, 8082, 8090, 11434 and non-loopback student endpoints; tests use no live ports.
- No change to `backend/` or `frontend/`.

## Migration

None.

## Not run / known limits

- Judge and student-model runs are later tasks; `bench/inputs` for `fit` are the synthetic `job` + validated `profile` dicts (there is no Jinja template for fit), and `answer_evaluation.inputs.transcript` carries the strong answer while `expected.answers` carries all three ranking variants for the runner.
- `cv_tailoring` expected facts follow the production `_select_relevant_cv_slices` ordering exposed in its `inputs.master_cv`; `cover_letter` expected facts follow the candidate master CV order matching `inputs.tailored_cv`.
- No `data/`, `.env*`, `${HATCH_HOME}` or live-container access was attempted.

Ready for review: yes — branch `spike/s1-gen-cases` only, not pushed.
