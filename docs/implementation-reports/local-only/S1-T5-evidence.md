# S1-T5 evidence — Laya decision-model comparison

Task / spec sections / ACs: S1 task 5, spec §2.1 LO9–LO11, §4 H2 and H3, §5.4, §5.5, §6, §9 (Laya rows), §12, §13, and `DECISION_LAYER.md`.

Baseline SHA → head SHA: `8bdb44cd834297883e938f7e17bb240866d1d12e` (`origin/main`) → this branch's single commit `feat(bench): Laya decision-model comparison` on `spike/s1-laya`.

OpenCode version · model ID · effort · switches (with reasons): OpenCode; model ID `opencode-go/muse-ember-1.1`; effort not exposed; no model switch. Teacher generation used OpenCode Go `kimi-k3.1-pro` over its OpenAI-compatible endpoint, not the implementation harness model.

Claude Code RED commit (HA only) and untouched-tests check output: not applicable (S1-T5 is not high-assurance). No protected test or protected document was edited; no `backend/` or `frontend/` file changed.

## Files changed

- `bench/run_laya.py` — H2 fit (`VegaAgent.fit` + `calibrate`, Apache-2.0 checkpoints) on training/calibration rows scored on held-out `fit.jsonl`; H3 classic-encoder zero-shot grounding plus production `grounding_validator` baseline; 250 ms RSS sampler; JSONL + Markdown results.
- `bench/gen_laya_cases.py` — cached teacher generation for `laya_fit_train.jsonl` and `grounding_pairs.jsonl` with balance, disjointness and number-absence code checks.
- `bench/prompts/teacher_fit_train.md`, `bench/prompts/teacher_grounding.md` — teacher prompts written from scratch (invented companies/people only).
- `bench/cases/laya_fit_train.jsonl` — 240 rows (120 good / 120 poor, 10 industries, 10 existing synthetic candidates), disjoint from held-out `fit.jsonl` (20 rows, never used in fit/calibrate).
- `bench/cases/grounding_pairs.jsonl` — 64 pairs (32 grounded / 32 fabricated; 8 each of invented employer, invented number, invented skill, inflated scope).
- `bench/requirements-laya.txt` — pins `laya==0.5.5`.
- `bench/tests/test_run_laya.py`, `bench/tests/test_gen_laya_cases.py` — metric maths, balance/disjointness/number-absence checks, fake-engine runner tests (no network, no model download).
- `bench/results/laya-20270101-s1-laya.jsonl`, `bench/results/laya-20270101-s1-laya.md` — real run outputs.
- `docs/implementation-reports/local-only/S1-T5-evidence.md` — this report.

## Environment and licence

- Venv: `~/hatch-review/laya/venv` (Python 3.12); HF cache `~/hatch-review/laya/hf/hub` (offline in the real run; snapshots prefetched at the pinned revisions).
- `laya==0.5.5` (pinned above); transitive `vegaml 0.20.8` is the Apache-2.0 engine library `laya` requires. **`vegaml-learn` was never installed or imported**: no `vegaml-learn` distribution present and `importlib.util.find_spec('vegaml_learn')` is `None`. Only `fit`/`calibrate` on Apache-2.0 checkpoints were used.
- Models (from result metadata): H2 `nandakishorm/vega-U` @ `0086015d15fcb924d8d734deaecefa85dec5457e` with backbone `Qwen/Qwen3.5-0.8B` @ `2fc06364715b967f1860aea9cf38778875588b17`; H3 `convaiinnovations/laya` @ `55cf4c4ebb4ebe31b2550e8bdf3bd21b99753851`.
- CPU: `Intel(R) Core(TM) i7-10610U CPU @ 1.80GHz`, torch 4 threads.

## Case generation (real)

Spec §5.4 (L0 assets lost). Teacher `kimi-k3.1-pro` on `https://opencode.ai/inference/go/openai/v1` via `bench/gen_cases.py` client/caching machinery, key from named env var `OPENCODE_GO_API_KEY` (value never printed, logged, stored or put in provenance).

- First pass was cut short by the OpenCode Go 5-hour usage limit (HTTP 429); 200 fit rows had been written and persisted before the limit.
- Resume after the limit reset: `fit_train: generated=39 skipped=200 retried=8 attempts=51 errors=1` (last error `laya-fit-240: completion response has no text content`), then `generated laya-fit-240 in 1 attempt(s)` on a final repair run. `grounding: generated=64 skipped=0 retried=0 attempts=64 errors=0`.
- Code checks after generation: `fit_train rows: 240 labels: {'good': 120, 'poor': 120} industries: 10 candidates: 10`; `grounding rows: 64 labels: 32 grounded / 32 fabricated`; invariants PASS (balance, coverage, uniqueness, held-out disjointness, invented-number absence).

## RED

No separate RED commit: tests and implementation landed together for this non-HA spike task. Early failures while wiring the generator (missing fit rows on the first pass, grounding 429s) were environmental (teacher usage limit), not code defects; see generation above.

## GREEN: commands, exit codes, counts

```text
$ PYTHONPATH=backend python -m pytest -q --no-cov -p no:cacheprovider bench/tests
94 passed
exit 0

$ ruff check --config backend/ruff.toml bench/
All checks passed!
exit 0

$ python scripts/check_docs.py
Documentation validation passed.
exit 0

$ git diff --check
(no output)
exit 0
```

Rerun at commit time to confirm the same counts with the committed case/results files present.

## Real run

Command (from `bench/` worktree root, pre-fetched pinned snapshots, offline):

```text
$ HF_HOME=$HOME/hatch-review/laya/hf HF_HUB_CACHE=$HOME/hatch-review/laya/hf/hub HF_HUB_OFFLINE=1 \
  PYTHONPATH=backend /usr/bin/time -f 'wall=%e s maxrss_kb=%M' \
  /home/asoni/hatch-review/laya/venv/bin/python bench/run_laya.py --task all --run-id 20270101-s1-laya
wrote /tmp/opencode/s1-laya/bench/results/laya-20270101-s1-laya.jsonl (150 rows)
wrote /tmp/opencode/s1-laya/bench/results/laya-20270101-s1-laya.md
wall=1778.35 s maxrss_kb=5601748
run_laya exit=0
```

Wall time 1778.35 s (fit 1451.03 s + calibrate 205.16 s dominate). Peak process RSS from the 250 ms sampler: H2 5471.2 MB, H3 4267.9 MB (process `maxrss` 5,601,748 KiB ≈ 5470 MiB agrees).

### H2 — job fit (0.8B reader, fit + calibrate)

Train 180 / calibration 60 (stratified, disjoint) / held-out test 20 (`fit.jsonl`, never fitted or calibrated on).

| Metric | Value |
|---|---|
| Shortlist precision | 1.000 |
| Shortlist recall | 1.000 |
| Calibration error (ECE, 10 bins) | 0.000 |
| Brier score | 0.000 |
| Share routed to review | 0.000 |
| Latency per job (mean / median / max ms) | 3265.6 / 3255.66 / 3587.02 |

Counts: 10 auto-shortlisted of 20 (TP=10 FP=0 FN=0 TN=10). Caveat: every test probability saturated to exactly 1.0/0.0, so ECE/Brier are 0.000 on this small, cleanly separable synthetic test set — not evidence of calibrated confidence on real adverts.

### H3 — grounding (classic encoder, zero-shot)

| Engine | Catch rate | False-alarm rate | Mean latency (ms) | Median latency (ms) |
|---|---|---|---|---|
| Laya classic encoder | 0.406 (13/32) | 0.031 (1/32) | 716.13 | 698.02 |
| `grounding_validator.validate` baseline | 0.250 (8/32) | 0.000 (0/32) | 0.26 | 0.22 |

By fabrication type (Laya): inflated_scope 2/8, invented_employer 5/8, invented_number 2/8, invented_skill 4/8.

## Regressions run

- Full `bench/tests`: 94 passed.
- Case invariants (balance/disjointness/number absence) pass on the committed case files.
- No `backend/` regression suite run (no backend file changed); baseline grounding uses production `grounding_validator` directly in the runner.

## Model calls in tests: fake / live

- Tests: fake engines and fake teacher only; no network, no model download.
- Live: teacher generation recorded above (Kimi K3.1 Pro via OpenCode Go) and the offline Laya run recorded above (no network except the pre-fetched pinned snapshots).

## Privacy / deletion / fencing evidence

- Synthetic data only: invented companies/people in all teacher outputs; no `profile.yaml`, real CV, `data/`, `${HATCH_HOME}`, `.env*` or real document was read or sent to the teacher. API key value is absent from case rows, provenance, results and logs of the committed files.
- Venv and HF cache live under `~/hatch-review/laya/` (never `~/.cache`); models were read from the pinned snapshots offline.
- No port 3000/8000/8080/8081/8082/8090 was used; no student server was started by this task.

## Migration

None. No schema or database change.

## Not run / known limits

- H2 probabilities saturated (see caveat above); the 20-row synthetic test set is cleanly separable by construction, so perfect scores should not be extrapolated.
- Fit is slow on this CPU fallback path (1451 s fit + 205 s calibrate; transformers reports missing `causal_conv1d`/`flash-linear-attention` kernels on this device). Results are a comparison data point, not a latency claim for other hardware.
- Laya classic checkpoint printed an uncalibrated-temperature warning at load; grounding probabilities are used only at the 0.5 flag threshold.

Ready for review: yes — implementation, committed cases and real results are in; see caveats above.
