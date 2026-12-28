# L1-D evidence — documentation

Task / spec sections / ACs: L1-D in `docs/implementation-specs/active/2026-11-30-local-only-hatch.md` §10 (with the L1 done-when list): document merged L1-A (#172), L1-B (#173) and L1-E (#174) on `origin/main`, plus L1-C branch behavior from `decision/l1-c-dismissal-archive` (PR #186). Docs match the code: label provenance and single `match_score` owner; rule rate/location on every path with legal-fit cap; removed `scoring_context`; dismissal/archive separation and metadata-only `user_edits`.

Baseline SHA → head SHA: `6fb2489aee610394ef33e68734a14b880b06dbbf` (`origin/main`, fetched) → the documentation commit on `decision/l1-d-docs` containing this report (its own hash is reported in the hand-off because a commit cannot contain its own SHA).

OpenCode version · model ID · effort · switches (with reasons): harness-reported `opencode-go/deepseek-v4.1-flash`; opencode version and effort not exposed to the agent; no model switch.

Claude Code RED commit (HA only) and untouched-tests check output: not applicable (L1-D is documentation only). No protected test or protected document was edited.

Files changed (one line each: responsibility):

- `docs/architecture/DECISION_LAYER.md` — §3.1 rows, §5 teacher-label wording per LO9, §5.4 done per item, §10 decisions DL1–DL3, status line and `last_verified`.
- `docs/architecture/AI_ARCHITECTURE.md` — Model Tiers rows and Decisions Versus Generation section for rule rate/location, legal-fit cap, removed `scoring_context`, label provenance and single `match_score` owner; decision-service profile wording aligned with DL3; `last_verified`.
- `docs/architecture/DATA_AND_STORAGE.md` — `label_sources`, `classified_at`, `sync_status` values, and `user_edits` JSON metadata shape with no email text; `last_verified`.
- `docs/implementation-reports/decision-layer/L1-D-evidence.md` — this report.

RED: test names and failure output (short): not applicable — documentation only; no test was added or changed.

GREEN: commands, exit codes, counts:

```text
$ python scripts/check_docs.py
Documentation validation passed.
exit 0

$ python scripts/check_readme_contract.py
README contract passed.
exit 0

$ git diff --check
(no output)
exit 0
```

Regressions run: none needed (documentation only; no code path changed). L1-A/L1-B/L1-E test evidence remains in their own reports.

Model calls in tests: none / fake — no model call or network request was made; no port 3000/8000/8080/8081/8082/8090 was used.

Privacy / deletion / fencing evidence: synthetic-data-only constraint observed; no `data/`, `.env*`, `${HATCH_HOME}`, real CV, transcript, recording or email content was read or written. No raw email text is documented as stored in `user_edits`.

Migration: heads before/after, downgrade/upgrade result: none — no schema change in this task; the L1-A migration head is unchanged.

PR #186 status: `decision/l1-c-dismissal-archive` (PR #186) was **OPEN** at head `c25564472c6b958361091a12eb0f9f3332606d8d` when this work started and when this evidence was recorded. L1-C behavior (`sync_status = "dismissed"`, 409 on unarchive, metadata-only `user_edits`) is therefore described as branch behavior and marked not yet merged; nothing claims L1-C is merged.

Not run / known limits:

- No backend tests were run: the change is documentation only and the requested checks are the documentation checks above.
- `AI_ARCHITECTURE.md` has no separate decision-point table; the Model Tiers rows and Decisions Versus Generation section are the corresponding rows/section and were updated.
- If PR #186 merges later, the L1-C qualifiers in the three architecture docs and this report need to be updated after rechecking against the merged code.

Ready for review: yes — the three architecture docs match the merged L1-A/L1-B/L1-E code and accurately describe the open L1-C branch, and all three required checks pass.
