# Security Policy

## Supported Versions

Hatch `0.30.x` is the supported release line. Security fixes target the latest `0.30.x` release and the latest commit on `main`. Older releases are unsupported.

This is a public portfolio release, not a commercial support program. Security fixes are handled on a best-effort basis.

## Security Model

Hatch is a self-hosted, single-user local workspace. It is not a multi-user cloud service.

- App lock protects the local workspace. It is not a cloud account and has no email recovery.
- The backend accepts browser requests only for trusted hosts and checks the origin of mutating requests.
- The Content Security Policy is enforced, and API documentation is available only in debug mode.
- Outbound requests for user- and advert-supplied URLs use the guarded fetch path.
- File and path handling uses shared containment checks, and untrusted documents are bounded.
- Provider secrets are managed on the host and are not entered through the UI in the easy-install flow.
- Cloud model providers receive data only when a provider is configured and an AI-backed action uses it. Local models keep prompts on the machine.
- Logs omit full URLs with query strings and raw exception text. Traces keep response previews empty by default.
- Dependency audits are blocking for Python, frontend, and template dependencies, with owner-approved exceptions only.
- Tag installs verify installer-module checksums, and CI actions are pinned by commit SHA.
- Logs, generated documents, backups and exports can contain job-search data. Treat them as sensitive and review them before sharing.
- Hatch prepares applications for review. It does not submit them without a user action.

## Reporting a Vulnerability

Please do not open a public issue for a suspected vulnerability. Report it privately by email:

`arvind_soni@hotmail.com`

Include:

- a concise description of the issue;
- affected files, routes, commands, or services if known;
- reproduction steps;
- whether local data, app-lock sessions, generated documents, or provider secrets may be affected.

Please do not include real API keys, private CV data, or sensitive job-search material in the report.
