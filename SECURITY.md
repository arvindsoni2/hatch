# Security Policy

## Supported Release Line

Hatch currently supports the latest commit on `main`.

This is a public portfolio release, not a commercial support program. Security fixes are handled on a best-effort basis through the current release line.

## Security Model

Hatch is a self-hosted, single-user local workspace. It is not a multi-user cloud service.

- App lock protects the local workspace. It is not a cloud account and has no email recovery.
- The backend accepts browser requests only for trusted hosts and checks the origin of mutating requests.
- Provider secrets are managed on the host and are not entered through the UI in the easy-install flow.
- Cloud model providers receive data only when a provider is configured and an AI-backed action uses it. Local models keep prompts on the machine.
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
