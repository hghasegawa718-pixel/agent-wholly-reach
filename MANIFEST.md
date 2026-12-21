# 交付包清单 / MANIFEST

本文件说明插件包中每类内容的作用，以及"完整档"与"精简档"的边界。

## 目录分类

| 路径 | 类别 | 完整档 | 精简档 | 说明 |
|---|---|:---:|:---:|---|
| `SKILL.md` / `AGENT_CONTRACT.md` | 运行时必需 | ✅ | ✅ | 技能入口、触发描述与统一输出契约 |
| `scripts/` | 运行时必需 | ✅ | ✅ | 适配器与命令实现（与 DRL 共享脚本逐字节同步） |
| `agent_wholly_reach/` (AWR) | 运行时必需 | ✅ | ✅ | CLI 包代码 |
| `references/` | 运行时必需 | ✅ | ✅ | 规则与边界文档 |
| `vendor/` | 运行时必需 | ✅ | ✅ | vendored 运行时（redcrack / scrapling-runtime / curl_cffi，精简档剔除 jedi/IPython/demo 等开发残留），许可证随附 |
| `tests/` | 开发 | ✅ | ✅ | 离线测试（精简档全绿，联网/历史回执自动跳过） |
| `assets/runtime-tools/` | 运行时必需 | ✅ | ✅ | ASR 模型等工具运行时 |
| `assets/douyin-abogus-1.6.125/` | 运行时必需 | ✅ | ✅ | 纯 Python 抖音匿名签名模块 |
| `assets/browser-bridge/pw.mjs` | 运行时必需 | ✅ | ✅ | 匿名浏览器桥脚本 |
| `assets/wmn-data.json` (AWR) | 运行时必需 | ✅ | ✅ | WhatsMyName 691 站点数据 |
| `assets/agent-reach/browser/cloakbrowser-*.zip` (DRL) | 可重装运行时 | ✅ | ✅ | 浏览器路线（douyin/xhs/zhihu/weibo）需要；可用 `research_agent_reach_setup.py` 重装 |
| `assets/live-receipts-*/` | **历史证据** | ✅ | ❌ | 实测回执与媒体样本（AWR 1.3GB / DRL 1.48GB），仅供审计，不影响运行 |
| `assets/cache/` | **本地缓存** | ❌ | ❌ | 运行时结果缓存（默认落至用户缓存目录，不打包） |
| `.venv/` (AWR) | **可重建环境** | ❌ | ❌ | Python 解释器与依赖，精简档用 `bootstrap.ps1` 重建 |
| `.git/` / `.github/` / `.pytest_cache/` / `__pycache__/` / `*.bak*` | 开发残留 | ❌ | ❌ | 版本控制元数据、备份与临时字节码 |
| `缝合记录.md` / `release-manifest.json` | 文档 | ✅ | ✅ | 集成记录与发布清单（严格无 BOM UTF-8） |

## 2026-12-20~21 侦探模式新增与文档整理（与 DRL 同步）

- `scripts/engine/research_provenance_trace.py`：失传媒体/物证溯源工具箱（`inspect` / `compare` / `wayback` / `sources` / `add` / `report` / `version`）；由 `scripts/drl.py detective ...` 路由，双包同步。
- `scripts/adapters/baidu/research_tieba_aiotieba.py`：贴吧只读适配器（aiotieba 4.8.4；`threads` / `search` / `thread`），配套 `tests/test_tieba_aiotieba.py`。
- `scripts/adapters/sohu/research_sohu_author_feed.py`：搜狐公开作者页 feed 捕获（CloakBrowser），滑块返回 `WALL_SLIDER`；旧 rVideo/旧播单边界属人工取证，不在该适配器内。
- `references/lostmedia-bilibili-fieldnotes.md`：领域档案，收纳平台接口边界与第二至第五辑 B站失传媒体案例（27条视频的蒸馏）；`README.md` 仅保留 Agent 工具编排与防呆索引，不再按日期追加研究日志。
- `scripts/INDEX.md` 重新生成（2026-12-21，321个脚本入口）；新增 `references/INDEX.md` 指向领域档案。
- **平台获取层对齐（2026-12-21）**：按“AWR=平台获取子集 / DRL=获取全套+研究引擎”补齐。50个AWR-only工具文件纳入DRL（23个获取适配器 + `awr.py`/`awr.ps1` + `agent_wholly_reach/` 核心模块 + `assets/wmn-data.json`）；25个DRL-only平台获取/解析/浏览器支撑文件回填AWR，并补齐AWR测试所需的`assets/public-archives/ctrip-comments-126481-source.json`（16.4MB公开归档）。纯研究/写作/证据综合脚本只留DRL。`scripts/sync_roots.py --check` 现同时审计共享漂移与AWR-only脚本缺失；当前DRL脚本339个、AWR脚本321个。另清理DRL根目录3个未被引用的MJS重复副本（AWR已有嵌套同名正本），并移除AWR核心包2个`.bak`备份文件，不计作工具。
- 回归：`tests/test_provenance_trace_detective.py` + `tests/test_tieba_aiotieba.py` 共15项通过；`drl.py detective version`、两适配器 `--help` 可用。
- **防呆补充（2026-12-21）**：README/SKILL 固化“B站视频双通道硬规则”（逐帧/高频抽帧逐张看图 + 独立音频转写+时间码对齐）；DRL README/SKILL/研究模式预设固化“开工前先问用户选模式、换线必须报告原因并由用户确认”。

## 精简档发布门禁

精简包通过 `build_slim_release.py` 构建，并在原子替换目标 `.zip` 前强制执行 4 项发布门禁：
1. 压缩包结构与禁止项检查（零 `.venv`/`.git`/`assets/cache`/`live-receipts-*`/IDE 残留/ZipSlip）；
2. 静态卫生检查（零 BOM、零个人路径泄漏、零语法错误、零断裂本地 import/文档链接、AWR/DRL 共享脚本 SHA-256 100% 一致、`bootstrap.ps1` AST 校验）；
3. 隔离环境 CLI 冒烟（`version`/`contract`/`doctor`/`walls`/`channels`/`resolve` 及 SSRF 拦截）；
4. 隔离解包全量离线 `pytest`（AWR + DRL 均要求 0 failed, 0 errors）。

## 证据保全

**精简档只是打包时排除，工作区 `~/.codex/skills/<包名>/assets/live-receipts-*` 完整保留**，
所有原始回执、哈希清单、媒体样本均未删除。需要审计时看工作区或完整档。

## 运行时依赖（精简档重建）

运行 `.\bootstrap.ps1`（或最小安装 `.\bootstrap.ps1 -CoreOnly`）即可自动检测 Python >= 3.10、建立 `.venv`、可编辑安装 `agent-wholly-reach` CLI 并运行离线测试。
