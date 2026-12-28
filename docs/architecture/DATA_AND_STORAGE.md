---
title: Hatch Data And Storage
document_type: architecture
status: current
implementation_status: not-applicable
applies_to: main
last_verified: 2026-12-28
supersedes: []
superseded_by: []
---

# Data And Storage

Hatch uses local files plus SQLite databases. The exact location differs slightly between developer/manual installs and easy installs.

## Storage Summary

| Data category | Storage location | Sensitive | Back up | Removed by reset | Removed by uninstall |
|---|---|---:|---:|---:|---:|
| Application database | `data/jobpilot.db` | Yes | Yes | Yes | Only with `--purge-data` |
| LangGraph checkpoints | `data/langgraph_checkpoints.db*` | Yes | Optional | Yes | Only with `--purge-data` |
| Profile and preferences | `data/profile.yaml` | Yes | Yes | Reset unless `--keep-profile` | Only with `--purge-data` |
| App-lock state | SQLite tables in `data/jobpilot.db` | Yes | Yes | Preserved by app-lock reset | Only with `--purge-data` |
| Master CV JSON and metadata | `data/master_cv.json`, `data/master_cv.meta.json` | Yes | Yes | Yes unless `--keep-profile` | Only with `--purge-data` |
| Imported resume files | `data/master_resume.*` | Yes | Yes | Yes unless `--keep-profile` | Only with `--purge-data` |
| Generated documents | `data/generated/` | Yes | Optional | Yes | Only with `--purge-data` |
| Coach recordings | `data/recordings/` | Yes | Optional | Yes | Only with `--purge-data` |
| Conversational Coach media | `data/coach-media/` (`HATCH_COACH_MEDIA_ROOT`) | Yes | Optional | Not yet removed by the reset scripts; delete a session in the app to remove its media | Only with `--purge-data` |
| Coach sessions, attempts, evaluations and transcripts | SQLite tables in `data/jobpilot.db` (`interview_*`, `session_*`, `coach_session_*`) | Yes | Yes | Yes | Only with `--purge-data` |
| Readiness loop data (patterns, focus areas, plans, briefs, debriefs, coverage overrides) | SQLite tables in `data/jobpilot.db` (`coach_*`) | Yes | Yes | Yes | Only with `--purge-data` |
| Derived-text cache | `coach_derived_text` and `coach_derived_sources` in `data/jobpilot.db` | Yes | No | Yes | Only with `--purge-data` |
| Upload temp files | `data/uploads/` | Maybe | No | Yes | Only with `--purge-data` |
| Host setup intent | `${HATCH_HOME}/config/ai_setup_intent.json` | No secret | Optional | Not removed by `reset-user-data.sh` | Preserved unless config is purged |
| Host runtime config | `${HATCH_HOME}/config/ai_runtime.json` | No secret | Optional | Not removed by `reset-user-data.sh` | Preserved unless config is purged |
| Host secrets | `${HATCH_HOME}/config/secrets.env` | Yes | Yes | Preserved by default | Removed only with `--purge-secrets` |
| Backend capabilities | `${HATCH_HOME}/config/backend_capabilities.json` | No | Optional | Preserved | Preserved unless config is purged |
| Probe results | `${HATCH_HOME}/probe/` and `${HATCH_HOME}/config/hardware_probe_latest.json` | Low | Optional | Preserved | Preserved unless config is purged |
| Local model files | `${HATCH_HOME}/models/` or `data/models/` | No | Optional | Preserved | Removed only with `--purge-models` |
| Host logs | `${HATCH_HOME}/logs/` | Maybe | Optional | Preserved | Preserved unless config/home is purged |
| Installer backups | `${HATCH_HOME}/backups/` | Maybe | Optional | Preserved | Preserved unless home is purged |

## Backup-Relevant Paths

Back up these first:

- `data/`
- `${HATCH_HOME}/config/`
- `${HATCH_HOME}/models/` if local model downloads are expensive to replace

## Job And Email Metadata

- `job_postings.label_sources` (JSON, nullable) maps `employment_type`, `ir35_status`, `working_pattern` and `seniority` to `rules`, `classifier` or `user`; an absent key or null column means the source is unknown. Precedence is `user` > `rules` (when the rule returned a value other than `unknown`) > `classifier`, and a writer replaces only lower-precedence values. Scrapers record `rules` for known labels at create; `PATCH /api/jobs/{id}` marks edited labels `user`; the classifier records `classifier` when it fills a lower-precedence or unknown label.
- `job_postings.classified_at` (DateTime, nullable) is set when the classifier processes a job. The classifier selects jobs with `classified_at IS NULL`. A known label with no recorded source ranks as `rules`, so the classifier fills only unknown or empty labels on legacy rows.
- `job_postings.sync_status` is `pending` by default and after an archived job is unarchived, and `archived` when auto-archive deactivates a job older than the configured cutoff (`is_active = False`). On the L1-C branch (PR #186, not yet merged at the recorded head), user delete sets `dismissed` (`is_active = False`) and a dismissed job cannot be unarchived: `unarchive_job` refuses with HTTP 409. On `main`, the built-in flows only set `pending` and `archived`.
- `follow_up_emails.user_edits` (Text, nullable) stores JSON metadata only, with no email text:

  ```json
  {"fields": [...], "body_change_ratio": 0.0, "edits": 0, "last_edited_at": "<UTC ISO>"}
  ```

  On the L1-C branch (PR #186, not yet merged at the recorded head), `PATCH /api/emails/{id}` writes it when a field changes: `fields` lists the changed fields (`subject`, `body`, `recipient_email`, `recipient_name`), `body_change_ratio` is the body diff ratio rounded to 4 decimals (0.0 when the body did not change), `edits` increments the previous count, and `last_edited_at` is a UTC ISO timestamp. A PATCH that changes no field leaves `user_edits` unchanged.

## Derived Data

The readiness loop stores text it derives from the user's sessions, stories and debriefs. Each derived row records its sources; deleting a source deletes what was derived from it. **Settings → Privacy → What Hatch remembers** lists and deletes derived data by kind, and keeps working when the readiness flags are off.

## Reset And Uninstall Rules

- `scripts/reset-user-data.sh` removes workflow data and can preserve profile and secrets.
- `scripts/reset-app-lock.sh` clears only app-lock configuration and sessions.
- `hatch uninstall` preserves user data unless purge flags are supplied.
