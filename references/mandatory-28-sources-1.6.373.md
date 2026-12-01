# 1.6.373 常驻强制 28 源

用户已明确要求：后续每道研究题在未另行缩小范围时，必须把新增 16 个来源与原 12 个社交平台一起当作强制检索对象。本机资产 [强制来源注册表](../assets/mandatory-source-registry-1.6.373.json) 列出 16 个平台 ID、标签、适配器、能力与边界。

新运行的 `research_runtime.py init` 默认生成 `research-community-consent-v3`：状态 `accepted`，`selection_mode=standing_mandatory_sources`，`selected_platforms` 同时包含原 12 平台与 16 个新增来源，`answer_source=standing_user_instruction`。这是用户在本会话中的明确常驻授权，不需要每题再问四选一；如需恢复旧交互，用 `--legacy-community-selection`。旧 v1/v2 数据库原样通过 `ensure_state`，不追溯扩张旧同意。

## 必做动作

1. 从 `community-status` 读取 28 个选中平台；v3 必须含全部 16 个 `mandatory_source_ids`。
2. 为每站生成并执行至少一次真实搜索动作，调用 `research_platform_search.py --platform <id>` 或注册表中相应适配器。搜索结果、空结果、登录墙、验证页都要保存回执；`delegate` 或只生成计划不算搜索。
3. 交付前写 `community-coverage.json`，用 `research_community_coverage.py` 检查。v3 必需平台为 28 个；漏掉任何强制来源都不能通过覆盖检查。
4. /media、评论、回复树与计数仍按各自合同验收。强制检索不等于全量读取；受限状态须标 `complete=false`。

## Qwen 登录提示

通义网页若点击发送后要求登录，先在当前正常浏览器只清除 `chat.qwen.ai` / `.qwen.ai` 的可见 Cookie 和本站 localStorage/sessionStorage，再重新载入官网并重试一次；不读取、转发或导出 Cookie 值，不改代理或身份。清除后仍要求登录则保留受限状态，按已配置 API 或用户明确选择的备用入口办理。不要反复清空或轮换身份。
