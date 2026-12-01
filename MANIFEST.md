# 交付与仓库分包清单（MANIFEST · v3.1.0）

本文件说明 `agent-wholly-reach` GitHub 仓库与 GitHub Releases 离线运行时包的分层边界。**仓库保留 100% 脚本、源码、参考文档与测试，未删减任何功能脚本。**

## 目录与分层对照

| 路径 | 类别 | Git 仓库 | Release 运行时包 | 说明 |
|---|---|:---:|:---:|---|
| `SKILL.md` / `AGENT_CONTRACT.md` / `UNRESTRICTED.md` | 核心契约与说明 | ✅ | — | 技能触发定义、单行 JSON 信封契约、解锁引擎文档 |
| `awr.py` / `agent_wholly_reach/` | CLI 核心源码 | ✅ | — | 零安装入口、路由器、归一化证据投影与导出器 |
| `scripts/`（265 个文件） | 适配器与引擎脚本 | ✅ | — | 全量采集、一手信源、定量分析与验真脚本（逐字节完整保留） |
| `references/`（266 个文件） | 规则与边界手册 | ✅ | — | 平台边界实测记录与运行规范 |
| `vendor/redcrack/` | 纯 Python 签名模块 | ✅ | — | 轻量纯 Python 辅助代码（0.16 MB） |
| `assets/` 轻量脚本与清单 | 运行时脚本/配置 | ✅ | — | `browser-bridge/pw.mjs`、`douyin-abogus`、`wmn-data.json`、OCR/ASR 清单、补丁纯 Python wheel 等 |
| `tests/`（263 个文件） | 离线测试套件 | ✅ | — | 裸克隆直接全绿；解压运行时包后全量二进制校验用例亦自动激活 |
| `vendor/scrapling-runtime/` & `vendor/curl_cffi*` | 预编译 Python 扩展与驱动 | `.gitignore` | ✅ | Windows 预编译依赖与 Playwright/Patchright 驱动（约 276 MB） |
| `assets/runtime-tools/` 二进制模型与可执行文件 | 本地媒体工具链 | `.gitignore` | ✅ | Whisper `ggml-base.bin`/`ggml-tiny.bin`、Tesseract OCR、`yt-dlp.exe`（约 322 MB） |
| `assets/agent-reach/runtime-tools/` & `ctrip-*-source.json` | 归档与辅助运行包 | `.gitignore` | ✅ | Playwright 节点模块归档与大体积公开归档样本 |

## 一键还原完整离线运行时

Release 附件名称：`agent-wholly-reach-runtime-win-x64-v3.1.0.zip`（随附 [`runtime-manifest.json`](runtime-manifest.json) 逐文件 SHA-256 校验表）。

```bash
python setup_runtime.py --repo hghasegawa718-pixel/agent-wholly-reach
# 或本地离线包：
python setup_runtime.py --from-file ./agent-wholly-reach-runtime-win-x64-v3.1.0.zip
```
