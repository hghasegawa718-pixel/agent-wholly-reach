# RFC-0001 Acceptance Status

Date: 2026-12-28
RFC: [drl-skill-rfc-20261228.md](<C:/Users/hghas/Documents/deepseek-harness/default-workspace/drl-skill-rfc-20261228.md>)
Closeout report: [drl-skill-rfc-20261228-closeout.json](<C:/Users/hghas/Documents/deepseek-harness/default-workspace/drl-skill-rfc-20261228-closeout.json>)

**Overall: partial.** The gate/tool layer and its contracts are implemented and tested. The RFC is not yet fully accepted because no fresh two-case pilot was run and DSH runtime enforcement of subagent duties/environment is outside this skill patch.

## Verified

- `research_gate.py` with reread receipts, canonical red-team check, composite hash, findings ledger, agent state, ledger/time/tier check, grounding delivery grade, exemptions manifest, negative/capability/quote/role checks.
- `drl.py gate` / `drl.py redteam` aliases.
- `drl.py start --fresh --as-of`.
- `research_manuscript.py revise` preserves `v0001/v0002` and chapter versions.
- `research_grounding_audit.py --apply-exemptions` requires `--exemptions-manifest`.
- Legacy baseline: 51 old audits reported as `legacy-v1`, canonical_ok=0; old files untouched.
- DRL targeted tests: 17 passed (`test_research_gate_v1.py` + manuscript regression class).
- AWR tests: 14 passed, 1 skipped (DRL-only manuscript test).
- DRL full offline suite: **1316 passed, 15 skipped** (`drl-gate-full-tests-20261228.log`); stale expected script hashes/reference docs and sogou mock were updated to current intentional adapter sources without changing fixture evidence hashes.
- AWR full offline suite: **1062 passed, 10 skipped** (`awr-gate-full-tests-20261228.log`); stale AWR-subset tests were updated to current adapter hashes/architecture and a live multi-provider scholar test now skips on transient provider degradation.
- `sync_roots.py --check`: 340 shared adapters, no drift; AWR subset satisfied.

## Still open before full RFC acceptance

1. Fresh two-case pilot (Q07 + Q09): directories initialized (`drl-skill-pilot-20261228`), real AWR all-platform receipts and reread receipts saved; full manuscript/redteam/findings/revise closure not yet run.
2. Full DRL and AWR offline suites are now green; keep regression runs in CI.
3. DSH runtime enforcement for:
   - research worker cannot spawn red-team agents;
   - child agents inherit `PYTHONUTF8=1` / `PYTHONIOENCODING=utf-8`;
   - agent start/finish state and wait/list reconciliation.
4. New-run ledger writer must use real `as_of`/`retrieved_at` and append-only action history; old `tools/publish.py` still exists only as legacy workspace script and must not be used for new runs.
5. Full semantic claim-quote entailment beyond archived-quote substring check (`quote-check`) remains red-team/human work.
6. Git commit/push has not been done (requires explicit user request).
