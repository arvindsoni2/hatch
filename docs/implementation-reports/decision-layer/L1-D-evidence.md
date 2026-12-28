# L1-D evidence — documentation

Task / spec sections / ACs: L1-D in `docs/implementation-specs/active/2026-11-30-local-only-hatch.md` §10 (with the L1 done-when list): document merged L1-A (#172), L1-B (#173), L1-C (#186 at `0df07b0`) and L1-E (#174) on `origin/main`. Docs match the merged code: label provenance and single `match_score` owner; rule rate/location on every path with legal-fit cap; removed `scoring_context`; dismissal/archive separation and metadata-only `user_edits`.

Baseline SHA → head SHA: `6fb2489aee610394ef33e68734a14b880b06dbbf` (`origin/main` before L1-C merged) → the documentation commit on `decision/l1-d-docs` containing this report (its own hash is reported in the hand-off because a commit cannot contain its own SHA). Merge commit from `git merge origin/main`: `de989e76e0b3d0bc0dfbf7cb265cee438e6b8477`; current `origin/main`: `bd0ff18e1ce72cdfd18772f9eb3ea35eecba7ae1`. L1-C merged in #186 at `0df07b0`.

OpenCode version · model ID · effort · switches (with reasons): harness-reported `opencode-go/deepseek-v4.1-flash`; opencode version and effort not exposed to the agent; no model switch.

Claude Code RED commit (HA only) and untouched-tests check output: not applicable (L1-D is documentation only). No protected test or protected document was edited.

Files changed (one line each: responsibility):

- `docs/architecture/DECISION_LAYER.md` — §3.1 rows, §5 teacher-label wording per LO9, §5.4 done per item, §10 decisions DL1–DL3, status line and `last_verified`.
- `docs/architecture/AI_ARCHITECTURE.md` — Model Tiers rows and Decisions Versus Generation section for rule rate/location, legal-fit cap, removed `scoring_context`, label provenance and single `match_score` owner; decision-service profile wording (joins the default `local-ai` profile from L2, not part of it in L1); `last_verified`.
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

PR #186 status: `decision/l1-c-dismissal-archive` (PR #186) merged to `main` at `0df07b0` (`Merge pull request #186 from arvindsoni2/decision/l1-c-dismissal-archive`). L1-C behavior (`sync_status = "dismissed"`, 409 on unarchive, metadata-only `user_edits`) was rechecked against the merged code at `origin/main` `bd0ff18` and is described as merged.

Not run / known limits:

- No backend tests were run: the change is documentation only and the requested checks are the documentation checks above.
- `AI_ARCHITECTURE.md` has no separate decision-point table; the Model Tiers rows and Decisions Versus Generation section are the corresponding rows/section and were updated.
- The L1-C qualifiers were removed from the three architecture docs and this report after rechecking the merged code on `main`.

Ready for review: yes — the three architecture docs match the merged L1-A/L1-B/L1-C/L1-E code on `origin/main`, and all three required checks pass.
