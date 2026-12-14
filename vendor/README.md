# vendor 依赖关系图（两个 skill 通用）

> 2026-12-14 重组。本文件是 vendor 目录的唯一权威说明——**改 vendor 结构必须先改这里**。

## 一、目录树

```
vendor/
├── runtime/                        Python 运行时（放进 sys.path）
│   ├── crawl4ai/Lib/site-packages/ 170 包：crawl4ai 0.9.6 + scrapper-tool 4.7.1
│   │                              + browser-use 1.0 + camoucat 0.5 的完整依赖闭包
│   │                              （numpy/pillow/pydantic/litellm/patchright/tiktoken…）
│   ├── extract/Lib/site-packages/  20 包：trafilatura 2.4 + markdown-this + readability
│   ├── scrapling/                 scrapling 本体 + playwright 1.64 + patchright
│   └── osint/                     sherlock + maigret + holehe + openosint（132 包，
│                                  16 工具 + MCP；适配器自动注入 bin/PYTHONPATH）
│                                  （顶层即 site-packages，无 Lib/ 包装）
├── browser/                       浏览器二进制
│   ├── chromium/                  Chromium 146（cloakbrowser 构建，chrome.exe 536MB）
│   ├── lightpanda/                lightpanda-linux-x86_64（74MB ELF，WSL2 执行）
│   └── camoucat/                  Camoufox Firefox（可选：research_camoufox.py --install）
├── node/
│   └── mdream/package/            mdream 2.2.1（JS 包 + win32-x64-msvc native binding）
└── pw-browsers/                   playwright 布局 junction 层（crawl4ai 适配器首跑自建）
```

## 二、适配器 ↔ vendor 依赖矩阵

| 适配器（scripts/runtime/） | runtime/crawl4ai | runtime/extract | runtime/scrapling | browser/chromium | browser/lightpanda | node/mdream | 备注 |
|---|---|---|---|---|---|---|---|
| `research_extract.py` | — | ✅ | ✅(lxml) | — | — | — | 纯 Python 提取 |
| `research_mdream.py` | — | — | —(node) | — | — | ✅ | 用 vendor 内 node.exe |
| `research_scraptool.py` | ✅ | ✅ | ✅ | — | — | — | curl-cffi 指纹梯子 |
| `research_crawl4ai.py` | ✅ | ✅ | ✅ | ✅ | — | — | CDP 模式，patchright 引擎 |
| `research_browser_use.py` | ✅ | ✅ | ✅ | ✅ | — | — | 需 LLM key（NEED_SETUP 否则） |
| `research_camoufox.py` | ✅ | ✅ | ✅ | — | — | — | 浏览器本体按需 `--install` |
| `research_lightpanda.py` | — | — | — | — | ✅ | — | WSL2 + ELF |

## 三、sys.path 契约（所有适配器必须遵守）

1. **顺序**：`runtime/crawl4ai` → `runtime/extract` → `runtime/scrapling` → `runtime/scrapling`（顶层）
2. **scrapling 特殊**：`vendor/runtime/scrapling` 直接加入（没有 `Lib/site-packages` 层）
3. **playwright/patchright 唯一性**：
   - `runtime/crawl4ai` 里**只有 patchright**（crawl4ai 0.9 默认引擎）
   - `runtime/scrapling` 里是 `playwright 1.64 + patchright`
   - **不要**在任一 runtime 里再放第二个 playwright（2026-12-14 删除了重复份，省 232MB）
4. **chromium 解析顺序**（adapters 内置）：本 skill `vendor/browser/chromium` → 兄弟 skill 的 `vendor/browser/chromium`（AWR 单装时走 fallback）

## 四、浏览器启动三条路径（按适配器）

| 适配器 | 引擎 | 启动方式 |
|---|---|---|
| crawl4ai | patchright | `subprocess` 启动 chromium `--headless=new --remote-debugging-port=<随机>` → 轮询 `/json/version` → CDP 连接（**不用 headless-shell**） |
| browser-use | patchright | `Browser(executable_path=chromium)` |
| camoufox | camoucat | `camoucat fetch` 下载到 `browser/camoucat`，`CAMOUCAT_PATH` 指向它 |
| lightpanda | WSL | `wsl -d <distro> -- /mnt/c/.../lightpanda fetch <url> --dump markdown`（冷启动自动重试一次） |

## 五、精简记录（2026-12-14）

| 动作 | 节省 |
|---|---|
| 删 crawl4ai-runtime 内重复 playwright（保留 patchright） | 232MB（两 skill 合计） |
| 删 AWR vendor/cloakbrowser-chromium（DRL fallback 接管） | 536MB |
| 删 __pycache__/.chm/包内 tests+docs | 492MB |
| live-receipts 证据压成 archive（移出 skill） | 2.8GB → 1.9GB zip |
| 删 scrapper-runtime（与 crawl4ai-runtime 同闭包重复） | 1.4GB |

## 六、加新工具的规则（防呆）

1. **先查 Windows/Py3.14 wheel**：`cp314-cp314-win_amd64` 优先；`cp314t`（free-threaded）**在标准解释器上加载会炸**（numpy 实测），只有纯 Python 包可以容忍
2. **依赖解析用 pip 闭包**：`pip install <pkg> --target <tmp> -i 清华镜像`（比手工剥洋葱快 10 倍；PyPI 官方源在本机 SSL 会间歇断流，脚本要带 8 次重试）
3. **放哪**：
   - 纯 Python 栈 → `runtime/<name>/Lib/site-packages`
   - 浏览器二进制 → `browser/<name>`
   - JS 包 → `node/<name>`
4. **适配器必须**：`--health`（JSON）+ `--json`（信封）+ NEED_SETUP 提示（缺依赖时给一条可复制的安装命令）
5. **同步 AWR**：适配器复制一份，runtime 目录复制一份（或 junction），`sync_roots.py --check` 必须 no drift
6. **hash 锁定测试**：改适配器内容会让 tests 里的 sha256 断言失效——跑测试拿 `- expected/+ actual` 对，写回测试常量
