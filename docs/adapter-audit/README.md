# 现有适配器正确用法与组合指南（2026-12-27 全量审计版）

> 依据：本轮对 DRL `scripts/` 下 **347/347** 个自有脚本（`.py/.mjs`，排除 `vendor/node_modules/__pycache__/assets`）逐个读源码、CLI 参数、输出契约，并在当时做了当前实测（LIVE / CLI_HELP / COMPILE / IMPORT / OFFLINE_TEST；未引用历史回执替代当前验证）。完整逐脚本细节见 [`CATALOG.md`](CATALOG.md)、[`CAPABILITY_MATRIX.md`](CAPABILITY_MATRIX.md)、[`ANTI_MISTAKES.md`](ANTI_MISTAKES.md) 与 `groups/*.md`（本目录）（8 组，347/347）；当前记录见 `_adapter-audit/receipts/`（审计工作区）。本轮未改 DRL/AWR 仓库源码，未 commit/push。


> **2026-12-29 计数注记**：本文的 347/333 为 2026-12-27 审计快照。之后 DRL/AWR 各新增 `research_gate.py`、`research_closure_v3.py`、`research_closure_v4.py`（各 +3），2026-12-30 实际自有脚本为 **DRL 353 / AWR 337**（含随后新增的 Word 导出/受控工作台工具；审计快照计数仍为旧值）；本审计正文未重跑，历史覆盖数仍保留原值。

> **2026-12-30 清理注记**：已删除 Firecrawl Docker 栈、Lightpanda WSL、Camoufox 适配器、gallery-dl 外部可执行适配器、browser-use 源码残留及安装器模式。下文/ `groups/`/`CATALOG.md` 是历史快照；当前能力以 `RUNTIME_CRAWLER_GUIDE.md`、`../../references/crawler-toolchain.md` 与实际 `../../scripts/INDEX.md` 为准。

## 读文档前先记住五条判读纪律

1. **`status=ok` 不等于“拿到全量业务数据”**：多数组合适配器用 `ok` 表示“本次取证流程完成”，真结果要看 `items[]/comments[]/rows_returned`、`total_hint`、`has_more`、`complete`、`stop_reason`。
2. **别用 0 评论/0 结果样本判死工具**：要先用有公开数据的代表目标（如抖音 `7694940173372575014`、Instagram `DeCPVhERA8e`），再看 `CLI_HELP`/导入/编译是否通过。
3. **CLI_HELP/COMPILE 只证明可加载**：不能写成“上游业务成功”；本目录每个脚本都明确标注当前验证方式。
4. **匿名窗口会重叠/截断**：`total_hint` 是平台提示，不是“应得唯一条数”；按 `cid/id` 去重，必要时重跑。
5. **别把旁路、搜索或推荐当原生站内搜索**：360/Yahoo 公开索引、feed/猜你喜欢、DataXAPI 免费导出都是明确标注的 fallback，不能冒充平台原生搜索/完整评论树。

## 平台组合速查（按正确顺序）

| 场景 | 正确组合与命令入口 | 硬边界/误判 |
|---|---|---|
| B站视频/弹幕/评论 | `research_bilibili_comments.py` 读评论；弹幕 `research_bilibili_danmaku_meta.py` / `_xml.py` / `_bas_package.py` / `_segments.py` → `_danmaku_union.py` 合并；大快照才用 `research_bilibili_all_layers.py` | `complete=false` 不等于失败；`--max-nodes` 不是网络预算 |
| 微博搜索/评论 | `research_weibo_search.py`（m.weibo.cn 匿名移动搜索）→ `research_weibo_comments.py` 及深层回复脚本 | PC visitor 登录墙不代表全站不可读 |
| 抖音评论 | `research_douyin_comments.py --cursor 0 --count 50` → 下一窗用返回的 `pagination.cursor`；自动合并 `research_douyin_comments_pages.py`；一层子回复 `research_douyin_child_replies_sfkj.py` / `_complete_reply_tree.py` | 0 评论样本无效；窗口重叠按 cid 去重；原生搜索仍 2483 |
| 抖音正文/详情 | `research_douyin_detail.py` 先试 `iesdouyin` 分享页 `_ROUTER_DATA`，失败再 CloakBrowser | 详情可读不代表搜索可读 |
| Instagram 评论 | `research_instagram_loggedout_comments.py --limit 500` 多页；备选 `research_instagram_anon_comments.py`、`research_instagram_adlicio.py`、`research_instagram_http_comments.py`；首屏可 DataXAPI free | 游客 GraphQL 间歇截断时重跑；不要拿一次 66 条当硬上限；完整子回复树仍登录墙 |
| Instagram 账号/主页/搜索 | `research_instagram_profile.py` 读公开 profile；`research_instagram_search.py` 走 Yahoo 索引；精确 joined_month 需 DataXAPI 或授权 | AgentReach 上游 `User not found` 不代表账号不存在 |
| 小红书笔记/评论/博主 | `research_xhs_search.py` 360 索引发现 → `research_xhs_public.py --mode note/user/feed`（可见窗口 `--show`）读正文/评论/博主资料；DataXAPI free 另读一级评论 | 原生站内搜索仍需登录；无头模式评论为 0 |
| 微信文章搜索 | `research_sogou_wechat.py`（iweixin 2026-12 优先）→ `research_wechat_search_multi.py` fallback | 旧 `research_wechat_search.py` 0 字节，不要用它判死 |
| 视频号评论 | `research_wechat_channels_dataxapi_free.py --mode browser`（AWR Scrapling real Chrome + `_cloudflare_solver`）拿首屏；`research_wechat_channels_wxdl.py` / `_wxdl_api.py` 需本机微信客户端桥 | 匿名 preview 仅元数据；无微信进程则 `channels/available=false` |
| 大众点评 | `research_dianping_rank.py` / `_shop.py` 读榜单与店铺；`research_dianping_reviews_index.py` 取 Yahoo 评论摘录；实时完整评论仍需登录/H5guard | Yahoo 摘录不是实时完整评论 |
| 闲鱼 | `research_xianyu_mcp.py --mode feed/recommendations/suggest` 可用；`research_xianyu_item_mtop.py` 读单品；关键词搜索当前会话过期/RGV587 | 推荐流不能冒充搜索结果 |
| Reddit/Tumblr/TikTok/YouTube | 见 `groups/D_reddit_tumblr_tiktok_youtube.md`：Reddit GQL/Redlib、TikTok TikWM/签名 API、Tumblr canonical、YouTube Innertube/Invidious/Piped/transcript | Arctic Shift 301/500、Jina invalid_json 是上游边界 |
| 通用运行时/浏览器 | `runtime/research_cloakbrowser.py`、`research_scrapling.py`、`research_public_browser.py`、`research_public_index.py`、`research_fetch_fallback.py` | CLI_HELP/COMPILE 不等于上游业务成功 |
| 研究引擎/工具 | `tools/research_record.py`、`research_ledger.py`、`research_manuscript.py`、`engine/research_grounding_audit.py`、`research_comment_analytics.py` | 研究工具成功不等于平台取数成功 |

## 逐脚本审计文档

- [`CATALOG.md`](CATALOG.md)：347 个脚本快速索引 + 正确组合表。
- `groups/A_bilibili_weibo.md`：44/44
- `groups/B_douyin_instagram_x.md`：48/48
- `groups/C_wechat_xhs_dianping_xianyu_ecom.md`：41/41
- `groups/D_reddit_tumblr_tiktok_youtube.md`：42/42
- `groups/E_misc_and_domestic_vertical.md`：45/45
- `groups/F_other_platforms.md`：42/42
- `groups/G_root_access_tools_engine.md`：43/43
- `groups/H_runtime.md`：42/42

每组报告每脚本固定字段：类型、能做什么、不能/边界、正确用法、当前实测（时间/方式/命令/status/关键输出/回执）、常见误判、依赖、建议组合。

## 审计台账复核

```bash
python -X utf8 "$ADAPTER_AUDIT/check_coverage.py"
# 预期：8/8 reports, 347/347 covered_unique, 0 missing, 0 duplicate headings
```


## 文档目录结构（防呆导航）

| 文件/目录 | 用途 |
|---|---|
| `docs/README.md` | 文档总入口 |
| `docs/adapter-audit/README.md` | 本文件：总则、组合指南、平台矩阵入口、审计范围 |
| `docs/adapter-audit/ROLES.md` | 工具职责分层与 CloakBrowser/通用爬虫使用决策（先读） |
| `docs/adapter-audit/CAPABILITY_MATRIX.md` | 按平台/层的当前能力、已验证路径、硬边界 |
| `docs/adapter-audit/ANTI_MISTAKES.md` | 高频误判与开工前检查表（先读） |
| `docs/adapter-audit/CATALOG.md` | 347 个脚本的完整快速索引 |
| `docs/adapter-audit/RUNTIME_CRAWLER_GUIDE.md` | 爬虫/浏览器/抓取运行时整合与防呆（42 runtime 脚本） |
| `docs/adapter-audit/VERIFICATION_GAPS.md` | 首轮 94 个非 LIVE 脚本逐项分类、补测与阻塞 |
| `docs/adapter-audit/PLATFORM_LIVE_MATRIX.md` | 各平台真实网页实测结果与无用适配器清理/整合记录 |
| `docs/adapter-audit/groups/` | 8 组逐脚本详细报告（每脚本 8 个字段）；`groups.json` 清单 |
| `scripts/INDEX.md` | 当前脚本目录清单（按实际文件生成） |
| `README.md` | 项目入口、安装、运行、平台重点章节 |
| `SKILL.md` | Agent 技能正文与执行闸门 |
| `AGENT_CONTRACT.md` | AWR 对照契约 |

> 本目录的 `docs/adapter-audit/` 是 DRL 与 AWR 各自保留的同一份可移植副本；完整当前实测原始回执与 `check_coverage.py` 在审计工作区 `C:\Users\hghas\Documents\deepseek-harness\default-workspace\_adapter-audit\`。文档更新后运行 coverage 检查，预期 `347/347 covered_unique, missing=0, duplicate_headings=0`。
