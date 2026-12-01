# Security Policy

## Reporting a Vulnerability

Please report security issues privately to the repository maintainers via GitHub Security Advisories rather than public issues.

## Credential & Data Hygiene

- **Never include secrets in Issues or Pull Requests**: Do not paste personal cookies, session tokens, API keys, proxy credentials, `auth.json`, `unrestricted.json`, or `credentials-plaintext.*` contents into bug reports.
- **Local-Only Execution**: Both anonymous routes and local operator modes (`authorized_session` / `unrestricted`, documented in `UNRESTRICTED.md`) execute strictly on the operator's local machine using user-configured endpoints and never transmit credentials to any third-party telemetry server.
