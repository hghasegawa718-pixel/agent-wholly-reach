# Contributing

1. **Preserve Script & Envelope Compatibility**: Keep existing CLI flags, script entrypoints in `scripts/`, and single-line UTF-8 JSON schemas (`AGENT_CONTRACT.md` / `SKILL.md`) backward-compatible.
2. **Document Access Modes Clearly**: Tag every new route or adapter with its exact `access_mode` (`anonymous`, `unrestricted`, `official_api`, `authorized_session`, `user_client_bridge`, `licensed_service`) and document platform boundaries honestly.
3. **Never Commit Secrets or Heavy Binaries**: Never commit personal cookies, tokens, API keys, browser profiles, `unrestricted.json`, `credentials-plaintext.*`, or >50 MB binary runtime archives into Git. Heavy prebuilt runtime assets belong in GitHub Releases (`runtime-manifest.json`).
4. **Verify Before Opening a PR**: Run `python -m pytest -q` and ensure 0 failures.
