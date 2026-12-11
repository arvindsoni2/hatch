---
title: Hatch Security And Privacy
document_type: architecture
status: current
implementation_status: not-applicable
applies_to: main
last_verified: 2026-07-10
supersedes: []
superseded_by: []
---

# Security And Privacy

This document explains the current product security and privacy posture. It does not replace the repository-level [SECURITY.md](../../SECURITY.md).

## Supported Releases

Hatch `0.30.x` is the supported release line. Security fixes target the latest `0.30.x` release and the latest commit on `main`. Older releases are unsupported.

## Threat Model Scope

Hatch is a self-hosted, single-user local workspace. The current threat model focuses on protecting local job-search data, keeping provider secrets host-managed, and preventing accidental external action without user review.

The route, request, file, parser and model-prompt inventory is in [Security surface](SECURITY_SURFACE.md).

## App Lock

App lock protects access to the local workspace through a dedicated setup, unlock, and session flow. It is not a cloud account system and it does not provide email recovery.

## Browser And Backend Boundary

The browser can store local draft state and send product actions to the backend. The backend accepts only trusted hosts and checks the origin of mutating requests. The Content Security Policy is enforced, browser code is served from the app, and API documentation is available only in debug mode. Provider secrets are not entered through the UI in the current easy-install flow.

## Session Handling

The product uses a backend-managed unlock/session model. The frontend exposes unlock and security settings pages, while the backend remains authoritative for protected API access.

## Local Data Storage

Application, profile, and generated-document data remain local in `data/` plus `${HATCH_HOME}` for easy-install state.

## Provider Secrets

Easy-install provider secrets live in `${HATCH_HOME}/config/secrets.env` and are managed by the host CLI.

## Local-Model Privacy

When local AI is selected, prompts stay within the local Hatch workspace and `llama.cpp` services running on the same machine.

The approved decision layer (not yet implemented) keeps the same boundary: its decision service runs locally on the internal network, and training rows and fitted calibrations are derived user data that stay in the data directory, are never committed, and are deleted with their sources. See [Decision layer](DECISION_LAYER.md).

## Cloud Provider Disclosure

Cloud providers receive data only when a provider is configured and an AI-backed action uses it.

## Job Source Interaction

Discovery and import requests go from the backend to public job sources. User- and advert-supplied URLs use the guarded fetch path. Hatch does not hide that network interaction.

## CV And Document Sensitivity

Master CV files, generated CVs, cover letters, and interview materials should be treated as sensitive personal data.

## Conversational Coach

Conversational Coach is disabled by default with
`HATCH_COACH_CONVERSATIONAL_ENABLED=false`. When enabled, typed answers,
transcripts, audio, evidence snapshots, reports, and deletion receipts are
separate privacy surfaces. Audio defaults to `delete_after_processing` and
transcript deletion removes transcript-derived storage before a version-fenced
report rebuild. Hard deletion removes the session and owned child/media data;
only a bounded content-free receipt remains temporarily (30 days by default).

The conversational report uses named levels and grounded evidence statuses. It
does not infer emotion, confidence, personality, culture fit, or deception.
Exports omit raw audio and filesystem paths. Support diagnostics and telemetry
use registered content-free codes and bounded identifiers; prompt, transcript,
CV, job-description, and model-response bodies are not emitted.

If a cloud AI provider is configured, the provider may receive the answer,
transcript, selected evidence, or role context needed for that operation. Local
AI keeps those prompts within the local workspace. Review provider terms before
enabling cloud processing.

## Logs And Diagnostics

Docker logs, host logs, and diagnostic outputs may contain operational details. URLs are reduced to scheme and host in logs, exception text is replaced by the exception class, and trace response previews stay empty by default. Review logs before sharing publicly.

## Dependency Hygiene

Blocking audits cover every backend requirements file, the frontend, and the template package. Exceptions require an owner-approved allowlist entry with an expiry date. Dependabot updates are grouped weekly and limited to non-major updates on pinned runtimes, with the llama.cpp image ignored.

## Backup And Deletion

Backups should include `data/` and `${HATCH_HOME}/config/` when preserving a workspace. Reset and uninstall flows are intentionally narrower than “delete everything.”

## Data Boundary

```mermaid
flowchart LR
    Browser[Browser]
    Backend[Hatch backend]
    LocalData[(Local Hatch data)]
    SecretStore[(Host-managed secrets)]
    LocalModel[Local model]
    CloudModel[Optional cloud AI]
    JobSites[Public job sites]

    Browser -->|App-lock session| Backend
    Backend --> LocalData
    Backend --> SecretStore
    Backend -->|Local prompts| LocalModel
    Backend -->|Only when configured| CloudModel
    Backend -->|Discovery and import requests| JobSites
```

## Non-Goals

- No implied multi-user SaaS isolation model
- No claim that every prompt is always local
- No autonomous external application submission

## Vulnerability Reporting

Use [SECURITY.md](../../SECURITY.md) for reporting guidance.
