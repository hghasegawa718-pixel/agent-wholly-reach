# 验证缺口审计（352 脚本 / 2026-12-27 补充）

> 目的：回答“还有哪些没有实测/审计”。本文件从 8 组报告中筛出清理前首轮没有 LIVE 记录的 94 个脚本，逐项补测或说明为什么不适合 LIVE；按用户要求删除 12 个付费/凭据/browser-use 脚本后，当前 DRL=352、AWR=334，下表保留剩余 87 项（分类/补测仍适用）。不是把未 LIVE 的脚本当作坏掉。原始逐脚本回执仍在 `_adapter-audit/receipts/`；本轮补测原始输出在 `_adapter-audit/verification_supplement/`。

## 0. 结论

- 清理前首轮全量审计覆盖 364 脚本，其中 270 个含 LIVE 证据、94 个首轮只有 CLI_HELP/COMPILE/IMPORT/OFFLINE_TEST/只做门禁；清理 12 个付费/凭据/browser-use 后当前为 352（DRL）/334（AWR），剩余 87 项下表逐项说明。
- 本轮补测：新增 LIVE 证据 **11** 个（见下表），并额外发现/修复 **12 个平台视频适配器的 `research_media_full_read.py` 路径错误**；修复后 `research_instagram_video_media.py` 实测成功（4,225,980 bytes / 2 frames / 3 visual review paths）。
- 其余非 LIVE 均有明确原因：纯 helper/合并器/本地解析器/引擎/写操作/付费凭据/用户授权/当前环境未就绪；详见下方逐项表。
- 当前无法 LIVE 的关键阻塞：Camoufox health ok（AppData 缓存）但 example.com live 曾挂起；`research_logged_browser.py` 需用户授权 profile；写门禁脚本本轮已实际测试（见下）；mdream 已复测 LIVE 成功。

## 1. 本轮补测（当前实测，Asia/Shanghai）

| 脚本 | 当前实测结果 |
|---|---|
| `research_crawl4ai_live` | 0 / 7.33s / permiso. Esto no es un servicio; evitar utilizarlo para realizar pruebas o monitoreos.\n[Learn more](https://iana.org/help/example-domains)\n", "chars": 953, "content_hash": null}  |
| `research_scrapy_live` | 0 / 6.83s / ML-only capture; no browser interaction and no login/session unless configured externally.", "Optional same-domain following is bounded by --max-pages and a simple link budget."]}  |
| `research_scraptool_live` | 0 / 2.16s / examples without needing permission. This is not a service; avoid relying on it for testing and monitoring purposes.</p><script src=/s.js></script></body></html>\n", "chars": 577}  |
| `research_public_reader_live` | 0 / 1.06s / {"schema": "research-public-reader-v1", "status": "ok", "bytes": 374, "sha256": "28845badb4fb73918f2b7b43619ea38c985f9be00e67cf7c95678a5ec1e66a44"}  |
| `research_markitdown_url_live` | 0 / 9.48s / profiles supported by installed extras; no JS rendering or anti-bot bypass.", "URL conversion downloads through MarkItDown's own fetcher; complex sites may need a browser tier."]}  |
| `research_search_backends_live` | 0 / 3.93s /        "ok": true,       "last_reason": null,       "last_ok_at": "2026-12-27T18:38:59+0800",       "last_checked_at": "2026-12-27T18:38:59+0800"     }   },   "elapsed_ms": 3434 }  |
| `research_upstream_cli_list` | 0 / 0.24s / ilable": true,       "description": "Crawl4AI CLI (crwl)"     },     "crawlee": {       "available": true,       "description": "Crawlee CLI (project scaffold/runner)"     }   } }  |
| `research_video_ytdlp_live` | 0 / 7.19s /  comment tree.", "Reply limits follow yt-dlp's total,parents,replies,replies_per_thread tuple and optional max_comment_depth; defaults preserve the earlier total-only behavior."]}  |
| `research_instagram_igwatcher_live` | 0 / 0.45s / {"schema": "research-instagram-igwatcher-replies-v1", "status": "planned", "network_calls": 0, "note": "Add --send to perform one anonymous public read."}  |
| `research_instagram_video_media_live` | 2 / 12.38s / n file 'C:\\\\Users\\\\hghas\\\\.codex\\\\skills\\\\deep-research-loop\\\\scripts\\\\adapters\\\\instagram\\\\research_media_full_read.py': [Errno 2] No such file or directory\n"}  |
| `setup_crawler_runtimes_check` | 0 / 4.74s / ntime=True commit_match=True OK  curl-impersonate  upstream=True adapter=True runtime=True commit_match=True summary: 8/8 OK (root=C:\Users\hghas\.codex\skills\deep-research-loop)  |
| `sync_roots_check` | 0 / 1.01s / in sync: 356 shared adapters, no drift; AWR subset satisfied  |
| `drl_detective_version` | 0 / 0.58s / {   "ok": true,   "version": "1.0.0",   "schema": "provenance-trace-v1" }  |

> 补充：`research_instagram_video_media.py` 第一次补测因 `READER = HERE / "research_media_full_read.py"` 指向不存在的 adapter 同目录文件而 exit 2；已将 12 个平台媒体适配器统一改为 `_ROOT / "runtime" / "research_media_full_read.py"`，同步 AWR 后复测成功。`research_igwatcher_replies` 默认只做 plan，必须加 `--send` 才发网络；加 `--send` 后实测 `status=ok, comments_returned=15, replies_returned=4`。`research_fetch_fallback.py` 与 `research_browser_render.py` 的前轮修复保持通过（见 H_runtime 报告与 runtime guide）。

## 2. 首轮非 LIVE 脚本逐项分类（94/94）

| 脚本 | 首轮验证 | 本次结论/分类 |
|---|---|---|
| `scripts/adapters/bilibili/research_bilibili_danmaku_union.py` | CLI_HELP,COMPILE,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,COMPILE,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/adapters/bilibili/research_bilibili_wbi_core.py` | CLI_HELP,COMPILE,IMPORT | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,COMPILE,IMPORT 回执；非网络采集入口 |
| `scripts/adapters/bilibili/research_social_content.py` | CLI_HELP,COMPILE | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,COMPILE 回执；非网络采集入口 |
| `scripts/adapters/douyin/research_douyin_abogus.py` | CLI_HELP,COMPILE,IMPORT,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,COMPILE,IMPORT,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/adapters/instagram/research_instagram_comment_union.py` | CLI_HELP,COMPILE,IMPORT,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,COMPILE,IMPORT,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/adapters/instagram/research_instagram_igwatcher_replies.py` | CLI_HELP,COMPILE,IMPORT | **补测 LIVE** — 补测 LIVE（--send）：status=ok，comments_returned=15，replies_returned=4，stop=cursor_exhausted，0.45s（plan）+ send 成功 |
| `scripts/adapters/instagram/research_instagram_toolzer_union.py` | CLI_HELP,COMPILE,IMPORT,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,COMPILE,IMPORT,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/adapters/instagram/research_instagram_video_media.py` | CLI_HELP,COMPILE,IMPORT,OFFLINE_TEST | **补测 LIVE** — 修复 READER 路径后补测 LIVE：status=ok，bytes=4,225,980，frames=2，visual_review_paths=3，complete=false |
| `scripts/adapters/x/research_nitter_rss_union.py` | CLI_HELP,COMPILE,IMPORT,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,COMPILE,IMPORT,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/adapters/x/research_x_video_media.py` | CLI_HELP,COMPILE,IMPORT,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,COMPILE,IMPORT,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/adapters/reddit/research_reddit_receipt_union.py` | CLI_HELP,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/adapters/tumblr/research_tumblr_reply_union.py` | CLI_HELP,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/adapters/tumblr/research_visible_tumblr.py` | CLI_HELP,IMPORT | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,IMPORT 回执；非网络采集入口 |
| `scripts/adapters/youtube/research_visible_youtube.py` | CLI_HELP,IMPORT | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,IMPORT 回执；非网络采集入口 |
| `scripts/adapters/youtube/research_youtube_nested_tree.py` | CLI_HELP,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/adapters/youtube/research_youtube_transcript.py` | CLI_HELP,IMPORT | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,IMPORT 回执；非网络采集入口 |
| `scripts/adapters/baidu/research_visible_tieba.py` | COMPILE,IMPORT,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 COMPILE,IMPORT,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/adapters/misc/research_cooperative_ledger.py` | CLI_HELP,COMPILE | **阻塞/仅门禁** — 写操作门禁：仅 --help/编译，未提交状态 |
| `scripts/adapters/misc/research_external_writer.py` | OFFLINE_TEST | **阻塞/仅门禁** — 写操作门禁：仅 dry-run/plan，未传 --send |
| `scripts/adapters/misc/research_external_writer_configured.py` | CLI_HELP | **阻塞/仅门禁** — 凭据检查：仅 --check-config，未发外部请求 |
| `scripts/adapters/misc/research_groq_sdk_writer.py` | OFFLINE_TEST | **阻塞/仅门禁** — 写操作门禁：dry-run，未传 --send、未调用付费 SDK |
| `scripts/adapters/misc/research_holehe.py` | CLI_HELP | **阻塞/仅门禁** — 隐私/扫描面：仅 --check 外部程序，未发起邮箱站点扫描 |
| `scripts/adapters/misc/research_qwen_web_guest.py` | OFFLINE_TEST | **阻塞/仅门禁** — 写/发送门禁：仅 plan，未传 --send |
| `scripts/adapters/misc/research_qwen_writer.py` | OFFLINE_TEST | **阻塞/仅门禁** — 写操作门禁：dry-run，未传 --send |
| `scripts/adapters/misc/research_resume_pack.py` | CLI_HELP,COMPILE | **阻塞/仅门禁** — 写操作：生成快照/索引，仅 --help/编译 |
| `scripts/adapters/misc/research_social_mcp.py` | COMPILE,IMPORT,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 COMPILE,IMPORT,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/adapters/misc/research_visible_domestic.py` | COMPILE,IMPORT,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 COMPILE,IMPORT,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/adapters/misc/research_visible_social.py` | COMPILE,IMPORT,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 COMPILE,IMPORT,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/_paths.py` | COMPILE | **离线/helper/解析器（无需 LIVE）** — 已有当前 COMPILE 回执；非网络采集入口 |
| `scripts/access/authorized_recipes.py` | COMPILE | **离线/helper/解析器（无需 LIVE）** — 已有当前 COMPILE 回执；非网络采集入口 |
| `scripts/access/research_access_doctor.py` | CLI_HELP,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/access/research_agent_reach.py` | CLI_HELP,COMPILE | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,COMPILE 回执；非网络采集入口 |
| `scripts/access/research_agent_reach_setup.py` | CLI_HELP,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/access/research_authorized_browser.py` | CLI_HELP,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/access/research_dataxapi_free_export.py` | CLI_HELP,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/access/research_official_api.py` | CLI_HELP,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/access/research_wechat_channels_dataxapi_free.py` | CLI_HELP,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/drl.py` | CLI_HELP,COMPILE | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,COMPILE 回执；非网络采集入口 |
| `scripts/engine/research_calc_sandbox.py` | CLI_HELP,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/engine/research_comment_analytics.py` | CLI_HELP,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/engine/research_community.py` | COMPILE | **离线/helper/解析器（无需 LIVE）** — 已有当前 COMPILE 回执；非网络采集入口 |
| `scripts/engine/research_community_coverage.py` | CLI_HELP,COMPILE | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,COMPILE 回执；非网络采集入口 |
| `scripts/engine/research_deep_crawl.py` | CLI_HELP,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/engine/research_deep_doc.py` | CLI_HELP,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/engine/research_evidence_graph.py` | CLI_HELP,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/engine/research_grounding_audit.py` | CLI_HELP,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/engine/research_info_gain.py` | CLI_HELP,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/engine/research_provenance_trace.py` | CLI_HELP,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/engine/research_source_memory.py` | CLI_HELP,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/research_qwen_native_writer.mjs` | COMPILE,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 COMPILE,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/research_qwen_web_guest.mjs` | COMPILE,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 COMPILE,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/research_weibo_sdk_replies.mjs` | COMPILE,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 COMPILE,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/setup_crawler_runtimes.py` | CLI_HELP,COMPILE | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,COMPILE 回执；非网络采集入口 |
| `scripts/sync_roots.py` | CLI_HELP,COMPILE | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,COMPILE 回执；非网络采集入口 |
| `scripts/tools/research_audit_regress.py` | CLI_HELP,COMPILE | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,COMPILE 回执；非网络采集入口 |
| `scripts/tools/research_cooperative.py` | CLI_HELP,COMPILE | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,COMPILE 回执；非网络采集入口 |
| `scripts/tools/research_crawlfeed.py` | CLI_HELP,COMPILE | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,COMPILE 回执；非网络采集入口 |
| `scripts/tools/research_dashboard.py` | CLI_HELP,COMPILE | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,COMPILE 回执；非网络采集入口 |
| `scripts/tools/research_frontier.py` | COMPILE | **离线/helper/解析器（无需 LIVE）** — 已有当前 COMPILE 回执；非网络采集入口 |
| `scripts/tools/research_ledger.py` | CLI_HELP,COMPILE | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,COMPILE 回执；非网络采集入口 |
| `scripts/tools/research_manuscript.py` | CLI_HELP,COMPILE | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,COMPILE 回执；非网络采集入口 |
| `scripts/tools/research_record.py` | CLI_HELP,COMPILE | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,COMPILE 回执；非网络采集入口 |
| `scripts/tools/research_state.py` | CLI_HELP,COMPILE | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,COMPILE 回执；非网络采集入口 |
| `scripts/tools/research_workbench.py` | CLI_HELP,COMPILE | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,COMPILE 回执；非网络采集入口 |
| `scripts/runtime/_safe_extract.py` | COMPILE,IMPORT,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 COMPILE,IMPORT,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/runtime/research_crawl4ai.py` | CLI_HELP,OFFLINE_TEST | **补测 LIVE** — 补测 LIVE：example.com exit0，7.33s，chars=953 |
| `scripts/runtime/research_crawlee_runner.mjs` | COMPILE,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 COMPILE,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/runtime/research_jina_reader.py` | COMPILE,IMPORT,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 COMPILE,IMPORT,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/runtime/research_logged_browser.py` | CLI_HELP | **阻塞/仅门禁** — 需用户明确授权持久化浏览器 profile；不能匿名 LIVE |
| `scripts/runtime/research_markitdown.py` | CLI_HELP,OFFLINE_TEST | **补测 LIVE** — 补测 LIVE：URL example.com exit0，9.48s |
| `scripts/runtime/research_mdream.py` | CLI_HELP,OFFLINE_TEST | **阻塞/仅门禁** — 离线 --html 实测 30s timeout；主链路暂不可用（已记录） |
| `scripts/runtime/research_media_full_read.py` | CLI_HELP,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/runtime/research_pdf_layout.py` | CLI_HELP,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/runtime/research_pdf_text.py` | CLI_HELP,OFFLINE_TEST | **离线/helper/解析器（无需 LIVE）** — 已有当前 CLI_HELP,OFFLINE_TEST 回执；非网络采集入口 |
| `scripts/runtime/research_public_fetch_batch.py` | CLI_HELP,OFFLINE_TEST | **补测 LIVE** — 本轮 H 回执已有 example.com LIVE：count=1, ok=1 |
| `scripts/runtime/research_public_index.py` | COMPILE | **阻塞/仅门禁** — 无普通 CLI；内部 worker/模块接口，需先确认 agent-reach runtime；本轮仅编译 |
| `scripts/runtime/research_public_reader.py` | COMPILE | **补测 LIVE** — 补测 LIVE：example.com exit0，1.06s，bytes=374 |
| `scripts/runtime/research_rea_proxy_capture.py` | COMPILE | **阻塞/仅门禁** — 需启动 Edge/CDP 会话；本轮仅编译/静态验证，未启动浏览器 |
| `scripts/runtime/research_runtime.py` | COMPILE | **阻塞/仅门禁** — SQLite 状态机 CLI；本轮仅编译/静态验证，无端到端 receipts |
| `scripts/runtime/research_scrapling.py` | COMPILE | **补测 LIVE** — 补测 LIVE（--mode fast）：example.com status=ok，text_chars=172 |
| `scripts/runtime/research_scrapling_gate.py` | COMPILE | **阻塞/仅门禁** — 全方法门禁依赖真实 Scrapling 运行；本轮仅编译 |
| `scripts/runtime/research_scraptool.py` | COMPILE | **补测 LIVE** — 补测 LIVE：example.com exit0，2.16s，chars=577 |
| `scripts/runtime/research_scrapy.py` | COMPILE | **补测 LIVE** — 补测 LIVE：example.com exit0，6.83s |
| `scripts/runtime/research_search_backends.py` | COMPILE | **补测 LIVE** — 补测 LIVE：wiki_api provider_health ok，3.93s |
| `scripts/runtime/research_social_search.py` | COMPILE | **阻塞/仅门禁** — SQLite 状态门控 plan/read-public 依赖 --db/run；本轮仅编译 |
| `scripts/runtime/research_upstream_cli.py` | COMPILE | **补测 LIVE** — 补测 LIVE：--list exit0，0.24s；上游 CLI 均 available |
| `scripts/runtime/research_video_ytdlp.py` | COMPILE | **补测 LIVE** — 补测 LIVE：YouTube metadata search exit0，7.19s |

## 3. 仍待外部条件（要补 LIVE 需用户/环境满足）

- 环境：`research_camoufox.py --install`（2.4GB 浏览器）、`research_mdream.py`（离线原生绑定超时）；
- 写操作/隐私面：`research_external_writer*.py`、`research_groq_sdk_writer.py`、`research_qwen_writer.py`、`research_resume_pack.py`、`research_holehe.py` 等按门禁只做 dry-run/check。

> 文档同步后可用 `python scripts/sync_roots.py --check` 与 `_adapter-audit/check_coverage.py` 复核；本文件与 `RUNTIME_CRAWLER_GUIDE.md`、`groups/H_runtime.md` 一起读。

## 4. 2026-12-27 清理付费/凭据脚本 + 补环境 + 写/隐私门禁实测

### 4.1 已删除（DRL 与 AWR 同步）
- 付费/许可 API 适配器：`research_licensed_social.py`、`research_qwen_openrouter.py`、`research_apify_actor.py`、`research_everyinfra.py`、`research_feedmcp.py`、`research_socialtoai.py`、`research_dataxapi.py`、`research_fetcher_sh.py`、`research_reddit_fetcher.py`。
- 凭据/匿名不可用：`research_zocialcomment_comments.py`（删除前实测 `--send` 返回 `stage=count error="Sign in (free) to keep exporting."`，已非匿名可用）、`research_session_fetch.py`（依赖用户会话 Cookie/Token，无凭据时 `NEED_AUTHORIZATION`）。
- 需要 LLM key：`research_browser_use.py`（用户要求删除）；`setup_crawler_runtimes` 由 9 项降为 8 项（8/8 OK），`research_upstream_cli.py` 不再暴露 browser-use。
- 同步删除对应专用 tests、channel 注册、索引与活跃文档引用；历史 archive 不重写。当前 DRL=352 脚本，AWR=334 子集。

### 4.2 能补环境的已补/复测
- `research_mdream.py`：小 HTML 离线转换 exit0、`https://example.com` LIVE 成功（chars 16/156，含 BOM 属原文）；此前 30s timeout 不再复现，无需新增依赖。
- `research_camoufox.py`：适配器已识别本机 `%LOCALAPPDATA%/camoufox/camoufox/Cache` 已安装浏览器；`--health` 返回 `ok=true, browser=...`。但 `example.com` live 运行超过 90s 未返回被终止，暂不能称稳定可用（非“浏览器未安装”）。
- `research_firecrawl.py`/`firecrawl_local_stack.py`：Docker 本地栈 status HTTP 200；`setup_crawler_runtimes --check` 8/8 OK。

### 4.3 写操作/隐私门禁：本轮实际执行（隔离目录 `_adapter-audit/write_gate_tests/`）
- `research_holehe.py --email support@github.com`：真实扫描成功，`status=ok, sites_checked=122, sites_registered=5, sites_rate_limited=82, elapsed=14.0s`；生成 `holehe-result.json` 与 CSV。
- `research_external_writer.py`：真实写出 `plan.json/prompt.utf8.txt/request.json`（dry_run 计划）；`research_external_writer_configured.py --check-config` 返回 `configuration_available`；`--send` 实际调用 OpenRouter（free 模型，32 tokens）返回 `http_status=401, status=http_401_unauthorized`（说明配置存在但凭据无效，未伪造成功）。
- `research_groq_sdk_writer.py`：真实写出 `plan.json/plan.sha256/prompt.input.utf8.txt`（dry_run，`observed_http_requests=0`）；无 GROQ key 未发外部请求。
- `research_qwen_writer.py`：真实写出 `plan.json/prompt.utf8.txt/request.json`（dry_run）；无 DASHSCOPE key，未发外部请求。
- `research_qwen_web_guest.py`：真实写出计划 `qwen-web-guest.json`；`--send` 先返回 `requires_node_browser_bridge`，再用 `research_qwen_web_guest.mjs --send` 实测 `status=failed, error=page_input_hash_mismatch, attempts=0`（不伪造回复）。
- `research_resume_pack.py`：用隔离复制的小型 runtime DB/ledger 真实写入成功：`saved=true, context bytes=5494, sha256=497aeef6...; ledger_snapshot/index 写出`。
- `research_cooperative_ledger.py`：用隔离 frozen skill 副本 + 合成 ledger 真实写入成功：`saved=true, before_sha256=4e22acd6..., after_sha256=e298e0e8..., snapshot=...state.json.history/...json`（初始坏 proposal 被拒绝且 target unchanged，随后合法 proposal 写入成功）。

> 结论：写操作/隐私门禁脚本不是“只能 dry-run”；本轮已在隔离目录实际执行并留下回执。真正仍未完成的是需要有效用户凭据/付费额度的外部调用（付费脚本已按用户要求删除）和 Camoufox live 稳定性。
