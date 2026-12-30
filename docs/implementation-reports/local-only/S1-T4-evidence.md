# S1-T4 evidence — runner with latency and RAM capture

Task / spec sections / ACs: S1 task 4; spec §5.1, §5.3–§5.6, §6 "S1: Bench harness" (including reuse rules), §12, §13.

Baseline SHA → head SHA: `8bdb44cd834297883e938f7e17bb240866d1d12e` (`origin/main`) → this branch's single commit `feat(bench): runner with latency and RAM capture` on `spike/s1-runner`.

OpenCode version · model ID · effort · switches (with reasons): OpenCode; model ID `opencode-go/deepseek-v4.1-flash` (DeepSeek V4.1 Flash 1214); effort not exposed; no model switch. No teacher or judge model was called by this task.

Claude Code RED commit (HA only) and untouched-tests check output: not applicable (S1-T4 is not high-assurance). No protected test or protected document was edited; the only existing test file edited is `bench/tests/test_checks.py`, to extend the production question-validation test and add the company/candidate-name case.

## Files changed

- `bench/run.py` — CLI runner for one model × one job × N cases: model YAML/download/hash verification, production prompt rendering and system/user split, `BenchmarkLLMClient` calls with the job's `context_budgets.py` `max_output`, per-job deterministic checks, optional temperature-0 judge, result JSONL and Markdown writing.
- `bench/result_schema.py` — strict Pydantic `RunHeader`, `CaseResult`, `JudgeRecord` and `VariantOutput` JSONL round-trip helpers; no API-key fields.
- `bench/metrics.py` — mean/linear-interpolated percentile helpers, per-job and overall rates/means/p50/p95 latency/RAM/judge summaries, Markdown summary renderer.
- `bench/llama_server.py` — pinned-image `docker run` command builder, explicit port validation through `bench.ports.validate_endpoint`, `/health`-only startup wait, `/props` build read, cgroup v2 `memory.current` sampler (default 0.2 s interval) and `memory.peak` read, guaranteed `docker rm -f hatch-bench-<run_id>` cleanup on error, Ctrl-C and normal exit.
- `bench/models.yaml` — 19 GGUF entries from `backend/app/config/model_catalog.json` plus 7 §9 GGUF candidates verified against the Hugging Face API on 2026-12-30 (repo, pinned revision, filename, sha256, licence). Non-GGUF runtimes (Laya, embeddings, faster-whisper, Piper, OCR) are outside this llama-server runner.
- `bench/checks.py` — only the S1-T4 point 6 change: `schema_valid("question_generation", ...)` passes `allowed_entity_names=(case company_name,)` and `candidate_names` (first line of `inputs.candidate_summary` through `question_generator.candidate_name_aliases`, matching `question_generator.py:297`) to `_validate_questions`, matching `question_generator.py:372-378`.
- `bench/ruff.toml` — copies `backend/ruff.toml` rule selection (`E4`, `E7`, `E9`, `F`) for version-stable `ruff check bench/`.
- `bench/results/20261230-qwen3.5-0.8b-triage.jsonl` — end-to-end run header + 20 case rows.
- `bench/results/20261230-qwen3.5-0.8b-triage.md` — end-to-end Markdown summary.
- `bench/tests/test_result_schema.py` — round trip, judge/variants round trip, malformed rows/extra fields, no API-key fields.
- `bench/tests/test_metrics.py` — known-number mean/percentile maths, rates/means/p50/p95, per-job summaries, fabrication `None` counted as invalid and never grounded.
- `bench/tests/test_llama_server.py` — role settings, threads, exact image digest, loopback-only publish, read-only model mount, no-default/blocked-port guards, cleanup on health error/KeyboardInterrupt/docker-run failure, `/health`-only wait, `/props` build read, cgroup missing stop, memory sampler interval and per-case peak.
- `bench/tests/test_run.py` — end-to-end `run.py` against `httpx.MockTransport` student and fake RAM sampler, request payload/timings assertions, JSONL/Markdown output, model hash rejection before server start, `models.yaml` catalogue sanity.
- `bench/tests/test_checks.py` — added `test_question_generation_uses_company_and_candidate_names`; added `company_name` and `candidate_summary` to the shared question case fixture so existing production-validation tests exercise the same contract.
- `docs/implementation-reports/local-only/S1-T4-evidence.md` — this report.

## RED: test names and failure output (short)

No separate RED commit for this non-HA spike task. New tests and implementation landed together. The first combined suite run exposed two test-side fixture failures before GREEN:

```text
FAILED bench/tests/test_llama_server.py::test_cgroup_helpers_read_current_peak_and_stop_when_unavailable
FAILED bench/tests/test_metrics.py::test_summarize_cases_rates_means_and_fabrication_invalid
2 failed, 97 passed in 1.79s
```

Both were fixed in the tests (a callable fake runner and the correct full-set latency mean/p50/p95 expectations); no implementation behaviour was weakened.

## GREEN: commands, exit codes, counts

```text
$ PYTHONPATH=backend python -m pytest -q --no-cov -p no:cacheprovider bench/tests
99 passed in 1.54s
(exit 0; one pytest-asyncio deprecation warning about unset default fixture loop scope)

$ ruff check bench/
All checks passed!
(exit 0)

$ python scripts/check_docs.py
Documentation validation passed.
(exit 0)

$ git diff --check
(exit 0)
```

The focused suite ran with `/home/asoni/.venvs/hatch-p312/bin/python` (Python 3.12.16) and `PYTHONPATH=backend`.

## Real end-to-end run

- Model: Qwen3.5-0.8B Q8_0 (`qwen3.5-0.8b-q8-triage`), repo `bartowski/Qwen_Qwen3.5-0.8B-GGUF`, revision `f36b1ea49a332ede8fe5f389bbf5b3575ef71f48`, file `Qwen_Qwen3.5-0.8B-Q8_0.gguf`, license `apache-2.0`.
- Model directory: `/home/asoni/hatch-review/models` (outside the repository; default `~/hatch-review/models`). Downloaded from the pinned Hugging Face revision; verified before the run:

```text
$ sha256sum /home/asoni/hatch-review/models/Qwen_Qwen3.5-0.8B-Q8_0.gguf
7182e2362766bb9569209bbc24cf1a4cdfbb8ab161babdb2080c84fa62c08c2f  /home/asoni/hatch-review/models/Qwen_Qwen3.5-0.8B-Q8_0.gguf
```

That digest equals `bench/models.yaml` and `backend/app/config/model_catalog.json`.

- Container: pinned image `ghcr.io/ggml-org/llama.cpp:server-b12124@sha256:c0a11067c72bb1eb330b8bddbf9869274c195e596bf4fae55fd527102e644b85`; role `triage` (`--ctx-size 4096 --parallel 2 --reasoning off`); default threads; container name `hatch-bench-20261230-qwen3.5-0.8b-triage`; published `127.0.0.1:18197` only; model mounted read-only (`:ro,Z` for Fedora SELinux enforcement). `docker ps -a` after the run listed no `hatch-bench-*` containers.
- Server build read from `GET /props`: `b12124-8bed7cfb9`.
- CPU from `/proc/cpuinfo`: `Intel(R) Core(TM) i7-10610U CPU @ 1.80GHz`.
- Judge: not supplied; header `judge_model`/`judge_version` and every case `judge` field are `null`; no API key appears in results.
- Temperature: `0.3` (from `ModelSpec`/production `LLMClient` default), recorded in the header and sent on every student request. Max tokens for triage: `TRIAGE.max_output = 256` from `backend/app/agents/tools/context_budgets.py`.

Exact command:

```text
$ /usr/bin/time -f 'wall=%e s' env PYTHONPATH=backend /home/asoni/.venvs/hatch-p312/bin/python bench/run.py \
  --model qwen3.5-0.8b-q8-triage --job triage --role triage --port 18197 \
  --run-id 20261230-qwen3.5-0.8b-triage
wrote /tmp/opencode/s1-runner/bench/results/20261230-qwen3.5-0.8b-triage.jsonl
wrote /tmp/opencode/s1-runner/bench/results/20261230-qwen3.5-0.8b-triage.md
cases=20 errors=1 run_peak_ram_bytes=961712128
wall=175.95 s
```

Results (from the committed header, rows and Markdown summary):

- Cases: 20; errors: 1 (`triage-04: malformed_json`: 3 JSON attempts, last response truncated at the 256-token output cap after repetition). Schema validity 19/20 (95.0%); label accuracy 10/20 (50.0%; the 0.8B model returned `relevant: true` for every parsed case).
- Latency: mean 7802.4 ms, p50 6390.0 ms, p95 11341.2 ms; mean time to first token 2457.7 ms (p50 2435.5, p95 2674.6); mean tokens/s 22.02. TTFT is derived from llama.cpp server timings (`prompt_ms + predicted_ms / predicted_n`) because the required `BenchmarkLLMClient` is non-streaming; tokens/s comes from `timings.predicted_per_second`.
- Peak RAM: run peak from container cgroup v2 `memory.peak` = `961712128` bytes (917.2 MiB). Per-case peaks come from `memory.current` sampled by `MemorySampler` at 0.2 s intervals (<=250 ms); mean per-case peak 710.1 MiB, max 893.9 MiB.
- Created at: `2026-12-30T17:16:41.338866Z`; header `git_sha`: `8bdb44cd834297883e938f7e17bb240866d1d12e` (HEAD at run time; this results commit follows it).

## Regressions run

- Full `bench/tests` suite: 99 passed.
- `ruff check bench/`: passed. `python scripts/check_docs.py`: passed. `git diff --check`: passed.
- All eight job check paths were also exercised offline with a temporary one-case suite and `httpx.MockTransport` (triage, fit, jd_analysis, ats_keywords, cv_tailoring, cover_letter, question_generation, answer_evaluation): each produced the expected checks; fit recorded threshold `0.75` from `backend/app/schemas/profile.py:89 ScoringConfig.shortlist_threshold` default; answer_evaluation made three calls and ranked strong/medium/weak correctly; an optional judge smoke run with a MockTransport judge recorded score 4, temperature 0, model version, and no key in results.

## Model calls in tests: fake

All unit tests are offline: `httpx.MockTransport` for the student (and optional judge smoke run), fake process runners for Docker commands, fake RAM sampler for `run.py`. Live calls occurred only in the end-to-end run recorded above (20 cases, 22 HTTP attempts including the retry for `triage-04`); no live judge/teacher calls.

## Privacy / deletion / fencing evidence

- Synthetic data only: `bench/cases/*.jsonl` and candidate files; no `data/`, `.env*`, `${HATCH_HOME}`, real CV, transcript or recording was read. The model directory is `~/hatch-review/models`, outside the repository; the runner refuses a `--model-dir` inside the repository.
- No API key is stored or logged. Judge keys are read only through `bench.remote_client.OpenAICompatibleClient` from the named environment variable; the optional judge smoke run confirmed the key value is absent from results JSONL.
- Container ownership is one exact name `hatch-bench-<run_id>`; cleanup runs `docker rm -f` on that exact name in `__exit__`, in `start()` on health/start failure, and on `KeyboardInterrupt`; no other container is listed or touched.
- Ports 3000, 8000, 8080, 8081, 8082, 8090 and 11434 are rejected by `bench.ports.validate_endpoint`; there is no default port. The end-to-end run used `127.0.0.1:18197`.
- Endpoints are validated explicitly; `/health` and `/props` are called only on the bench loopback endpoint; `backend/benchmarks/runner.py` and `cli.py` are not imported or called.

## Migration

Not applicable; no schema or database change. No `backend/` or `frontend/` file changed.

## Not run / known limits / deviations

- **Triage prompt deviation:** `bench/cases/triage.jsonl` carries `job_classification.j2` inputs (`jobs_json`, `candidate_profile`, `prompt_contract`), but `job_classification.j2` emits classification fields and no `relevant`/`not_relevant` label, while S1-T4 requires `label_correct` and `bench/checks.py` supports `_TriageResult` (`relevant` bool). The runner therefore uses production relevance triage prompt `ScoringPrompts._build_triage_prompt` (`backend/app/agents/tools/scoring_contract.py`) with the case's job and candidate profile, not `render_prompt("job_classification.j2")`. No label threshold was invented. If the owner wants the job-classification template, the triage cases/checks need an agreed label mapping.
- **Structured-output prompt note:** template jobs use `render_prompt` and the production system/user split (`_split_jinja_output`); `fit` and `triage` use production `scorer_agent` prompt builders and add the production Pydantic result-model JSON schema to the system message because `BenchmarkLLMClient` only requests `json_object` (production uses grammar-enforced `with_schema`).
- **Cover-letter pair input:** `cover_letter` cases have no `master_cv` key, so the runner passes a copy with `master_cv = case.inputs.tailored_cv` to `pair_checks` (preserving `master_cv` when present), and passes the case's `tailored_cv` as the CV output as specified.
- **Judge:** optional path is implemented with temperature 0 through `bench/remote_client.py` and `bench/judge.py`; not run live because no judge URL/model/key was in scope for the end-to-end triage run. Rubric-less jobs (triage, fit, ats_keywords) have null judge fields even when a judge is configured.
- **models.yaml scope:** contains GGUF llama-server models only (19 catalog entries plus 7 §9 GGUF candidates); non-GGUF §9 runtimes are outside this runner. Extra candidate revisions/hashes were read from the Hugging Face API on 2026-12-30 and are pinned in the file.
- **Mount flag:** the model bind mount is `:ro,Z` rather than plain `:ro` because SELinux on this Fedora host denies plain read-only access; the mount is still read-only and the host model path is outside the repository.
- **Run outcome:** the live triage run produced one malformed-JSON case (output cap truncation) and 50% label accuracy (model answered relevant for all parsed cases). These are recorded benchmark observations, not harness failures.
- **Not checked:** no live Laya/embedding/transcription runners (later S1 tasks); no live remote judge; no backend regression suite (no backend file changed).

Ready for review: yes — branch `spike/s1-runner` only, not pushed; note the triage prompt deviation above for owner review.
