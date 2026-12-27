# 防呆清单（先读，再调用任何适配器）

1. **先查平台专用适配器，再升级通用反爬**：先看 `docs/adapter-audit/CAPABILITY_MATRIX.md`、`groups/` 对应报告，再决定 `research_*` 平台适配器 → CloakBrowser/Scrapling/公开索引 → 人工凭据。不要把 403/验证码直接写成“平台没内容”。
2. **别用 0 评论/空样本判死工具**：抖音评论用有公开评论的视频验证（如 `7694940173372575014`）；先跑 `--help`/源码确认参数，再换有数据目标。0 条可能是目标本身无评论。
3. **`status=ok` 先看四个字段**：`rows_returned/comments_returned/items`、`total_hint`、`has_more`、`complete/stop_reason`。有界样本不是全量；`total_hint` 是平台提示，不是“应得唯一数”。
4. **`CLI_HELP`/`COMPILE`/`IMPORT` 不代表 LIVE 成功**：本审计明确区分验证方式；引用能力时说明是 LIVE 还是仅可加载/离线测试。
5. **分页不要猜偏移**：把返回的 `pagination.cursor`/`end_cursor` 原样传给下一页；按 `cid/id` 去重；窗口重叠是正常的，不能把重复行算成新增。
6. **不要拿 fallback 冒充原生结果**：360/Yahoo 公开索引、推荐流/猜你喜欢、DataXAPI 免费导出、搜索引擎摘要必须保留 `via=` / `complete=false` / `limitations`；关键词搜索与评论是两条线。
7. **不要拿旧脚本判死替代脚本**：微信搜索优先 `research_sogou_wechat.py`（旧 `research_wechat_search.py` 0 字节）；小红书评论用可见窗口 `research_xhs_public.py --show`（无头模式评论为 0）；视频号评论用 DataXAPI free/客户端桥，不用匿名 preview 的 0 行判死。
8. **凭据/付费/写操作前先看门禁**：`--send` 才发网络；`DATAXAPI_API_KEY`/`FEEDMCP_API_KEY`/`APIFY_TOKEN`/会话 Cookie 等缺失时只能 plan/dry-run，不能伪造成功；付费额度/首屏限制原样记录。
9. **输出目录与状态文件按契约**：部分脚本要求未消费目录（如 `output_directory_already_consumed`）；先读 `--help`/源码再调用，产物 JSON 保留原始 hash/时间/状态，不要覆盖历史回执。
10. **DRL ≠ AWR 范围**：DRL 364 个自有脚本（平台获取 + 研究/写作/审计）；AWR 346 个（平台获取子集，差 18 个 DRL-only：研究/写作/台账工具与 `sync_roots.py`）。先确认你在哪个入口，别在 AWR 找 DRL-only 研究工具。
11. **动手前复核文档**：`scripts/INDEX.md` 只列文件，不证明可用；能力以 `docs/adapter-audit/` 当前审计为准。每次改动后跑 `python scripts/sync_roots.py --check` 与覆盖检查（见 `docs/adapter-audit/README.md`）。
12. **报告结论要带证据层级**：写清 `LIVE`/`CLI_HELP`/`COMPILE`/`IMPORT`/`OFFLINE_TEST`、时间、命令、回执路径、边界；不要把建议组合写成已验证全部数据。
