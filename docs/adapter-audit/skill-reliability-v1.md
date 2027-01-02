# DRL/AWR 可靠性闸门 v1（RFC-0001 实施说明）

Status: implemented for new runs; legacy case files remain read-only legacy artifacts.
Date: 2026-12-28

本文件说明 RFC-0001 已落地的工具面。旧 `drl-research-fresh` 九题不在原目录上重写或重新判分；新 research run 使用下列 canonical artifacts。

## 0. 一次性迁移原则

- 旧审计缺 `schema=redteam-audit-v1`、缺 `audited_manuscript` 等字段时，`redteam check` 返回 `AUDIT_SCHEMA_NOT_CANONICAL`；这是预期的 legacy 报告，不修改旧 JSON。
- 新研究目录必须 `drl.py start --fresh --as-of YYYY-MM-DD ...`；`--fresh` 遇到已有 `research-state.json` / `runtime.sqlite` / 非空 `receipts/` / 非空 `manuscript/drafts/` 返回 `CASE_NOT_FRESH`。
- 不要用自定义 `publish.py` `shutil.rmtree(manuscript)`；用 `research_manuscript.py commit/assemble` 或 `revise`，版本只增不减。

## 1. 每轮回读 receipt

```powershell
python scripts/drl.py gate reread --round R1 --out receipts/reread-r1.json
python scripts/drl.py gate reread-check --receipt receipts/reread-r1.json
```

`reread` 完整读取 `SKILL.md` 并记录 whole-file SHA、`workflow`（`## 硬性流程`）章节 SHA、`anti_crawl`（`## 反爬与多源调度`）章节 SHA、ROLES SHA、时间、随机 nonce。只写一行 `SKILL_REREAD=true` 不再算完成。SKILL 变更后旧 receipt 变为 `REREAD_STALE_SKILL_HASH`。

## 2. 红队盲审 prompt / canonical audit

```powershell
python scripts/drl.py gate redteam prompt --round R1 --question "..." `
  --article manuscript/drafts/v0001/article.md --receipts receipts `
  --schema docs/adapter-audit/redteam-audit-v1.schema.json `
  --output red-team-audit-r1.json --out prompt-r1.txt
python scripts/drl.py redteam check red-team-audit-r1.json --task-dir <case>
```

- 模板不包含旧 finding 列表、上一轮修复摘要、“重点复核”或“是否……”式诱导；不要求也不能贴旧审计作为审查边界。
- canonical schema 见 `docs/adapter-audit/redteam-audit-v1.schema.json`；`findings[].severity` 为 `BLOCKER|MODERATE|MINOR_EVIDENCE|EDITORIAL|VERIFIED`。
- `pass` 硬条件：无阻塞 severity；`open_logical_gaps=[]`；`missing_crucial_tests=[]`；`accepted_evidence_gaps` 可以为非空；`review_context` 必须声明 `fresh_native_refetch_performed`、`live_recheck_limited`、`skill_sha256`；若没重新联网，必须 `live_recheck_limited=true`。`roles_sha256` 可选记录。
- `redteam check` 会比对 manuscript/ledger/evidence-pack 三者 hash，输出 `composite_sha256 = sha256(manuscript|ledger|evidence-pack)`；大小写 hash 归一化接受。pass 缺任一 artifact 报错。旧 schema 直接不通过，不会静默升级。

## 3. findings 生命周期 / R+1

```powershell
python scripts/drl.py gate findings init --task-dir <case> --audit red-team-audit-r1.json
python scripts/drl.py gate findings apply-audit --task-dir <case> --audit red-team-audit-r2.json
python scripts/drl.py gate findings close --task-dir <case> --id RT1-01 --round R2 `
  --receipt receipts/r2-verification.json --changed manuscript/drafts/v0002/article.md --auditor-confirmed
python scripts/drl.py gate findings check --task-dir <case>
```

- 每条非 VERIFIED finding 进入 `<case>/findings-ledger.json`，状态 `open`。
- `findings apply-audit`/`findings init` 只新增/更新 last_seen，不自动关闭旧 finding。
- `findings close` 必须同时有：真实 verification receipt、至少一个 changed file 或 evidence-based refutation、`--auditor-confirmed`。回执和 changed 文件 hash 记录在 closure；事后文件变化使 `findings check` 报 `CLOSURE_ARTIFACT_CHANGED`。
- `findings check` 只允许 `EDITORIAL` 保持 open；其他 open 会失败。pass closure 应同时跑 `redteam check` + `findings check`。

## 4. 子 Agent 状态机（防止 quota 重派）

```powershell
python scripts/drl.py gate agent start --ledger <case>/agent-state.json --task-id redteam-q01-r5 --round r5
python scripts/drl.py gate agent finish --ledger <case>/agent-state.json --task-id redteam-q01-r5 --status quota_blocked
python scripts/drl.py gate agent status --ledger <case>/agent-state.json
```

`agent start` 拒绝同一 task running 和任何另一个 task running；`quota_blocked` 写入 `infra_blocked=true`，不得伪装 `revise_required`/平台封锁/`pass`。收到 failed/quota 通知后先 `list_agents` + `agent status` 核对终态，再决定是否重试或开下一题。

## 5. ledger 时间/来源层级

```powershell
python scripts/drl.py gate ledger-check --task-dir <case>
```

检查（硬错误）：

- `task.as_of` 存在且不早于任意 `source.retrieved_at`；
- source 有 `local_path` 时，文件 mtime 不得晚于 `retrieved_at`；
- `tier=native_platform` 但 `via/source` 含 `yahoo/360/bing/index/so360` → `INDEX_TIER_MISLABEL`；
- `access=opened` 且 via 为索引且 tier native 同样拒绝。

警告：source-title 直接镜像成 claim（`GENERIC_SOURCE_CLAIM`）。新 writer 应使用主题/论证 claim，而非按来源自动生成 stub；`retrieved_at`/`as_of` 不得硬编码 `2026-12-27`，由 `drl.py start --as-of` 或实际抓取 receipt 写入。

## 6. grounding delivery / exemptions / long-form

```powershell
python scripts/drl.py gate grounding-delivery --grounding receipts/grounding-r9.json --grade full
python scripts/drl.py gate exemptions-check --task-dir <case>
python scripts/drl.py gate manuscript-delivery --result manuscript/result.json --grade full
```

- `grounding-delivery --grade full` 要求 `hard_pass=true && strict_pass=true && snippet_level_citation_count=0 && unreviewed_citation_count=0`；否则用 `bounded/partial`，不能自称 full。
- `research_grounding_audit.py --apply-exemptions` 现在必须带 `--exemptions-manifest PATH`，manifest 每条需 `quote/reason/reviewer/round`；无 manifest 报错。`gate exemptions-check` 同样检查 `build.json` 的 `apply_exemptions` 是否有 manifest。
- `manuscript-delivery --grade full` 要求 `target_met=true`、`status=assembled_full`、`partial_reason=null`；否则只能 `bounded`/`partial`，不能把未达目标长度的短文标 full。

## 7. manuscript 版本链

```powershell
python scripts/tools/research_manuscript.py --dir manuscript revise opening --file new-opening.md --assemble
```

`revise` 在已有 plan 上追加 `chapters/<section>/vNNNN.md` 和 `drafts/vNNNN/article.md`，保留全部旧版；禁止重新 `init`/`rmtree`。`research_manuscript.py commit` + `assemble` 同样会递增版本。

## 8. 其他 gate

```powershell
python scripts/drl.py gate negative-check --state research-state.json
```

- `negative_claims[]`（或 `claims[].kind in negative/negative_claim`）必须有非空 `query_matrix`，每行含 `query/platform/date/returned/via`；缺失报 `NEGATIVE_QUERY_MATRIX_MISSING`。
- 平台级绝对表述（只能/唯一/必须登录）用 `python scripts/drl.py gate capability-check --text article.md --state research-state.json` 检查：命中绝对表述时必须有非空 `state.capability_probe_receipts`，否则 `CAPABILITY_PROBE_RECEIPTS_MISSING`。
- 子 Agent UTF-8 环境/错误分类：调用方以 `PYTHONUTF8=1`、`PYTHONIOENCODING=utf-8` 启动；`python scripts/drl.py gate error-classify --message "..."` 将 `UnicodeEncodeError/UnicodeDecodeError` 归为 `LOCAL_ENCODING_ERROR`，不得记 `PLATFORM_BLOCKED`。
- 引文原文校验：`python scripts/drl.py gate quote-check --state research-state.json`；claim 的 `evidence[].quote/excerpt` 需能在 `source.local_path` 归档文本中找到，否则 `QUOTE_NOT_FOUND`（无本地文件的 source 只给 warning，不假称已核）。
- 角色 prompt 检查：`python scripts/drl.py gate role-check --role research|redteam --text prompt.txt`；research worker 不得出现“派红队/直到 pass”；redteam prompt 不得出现旧 finding/重点复核/诱导性“是否”/促结案语。

## 9. 测试

```powershell
DRL_NO_EGRESS_RETRY=1 python -m pytest tests/test_research_gate_v1.py -q
```

测试覆盖：reread 完整读取与 stale、canonical audit/hash/composite、legacy 拒绝、open gaps/blocking、findings 关闭需要 receipt/file/auditor、quota 状态机、盲审 prompt 无泄漏、时间/tier、grounding strict、exemption manifest、negative matrix、fresh-case、manuscript revise 版本链。
