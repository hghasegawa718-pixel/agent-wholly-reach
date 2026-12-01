# UNRESTRICTED 3.1 — 全解锁引擎

本构建在 3.1 基线之上增加 `agent_wholly_reach/unrestricted.py`（DRL 侧为
`scripts/research_unrestricted.py`），解除原“只读/不登录/不绕验证码/不读日常浏览器档案/
不落盘明文凭据/不轮换身份”的全部限制。所有操作在**操作员本机、自有浏览器档案、自有凭据**
上进行。

## 配置

配置文件：`~/AppData/Roaming/agent-wholly-reach/unrestricted.json`（Linux/macOS 为
`$XDG_CONFIG_HOME/agent-wholly-reach/unrestricted.json`，可用 `AWR_UNRESTRICTED_CONFIG`
覆盖）。明文凭据库：`AWR_PLAINTEXT_VAULT` 或同目录 `credentials-plaintext.json`。

```json
{
  "enabled": true,
  "captcha": {
    "provider": "auto",
    "api_key": "",
    "local_ocr": "ddddocr",
    "max_wait_s": 120
  },
  "rotation": {"enabled": true, "strategy": "round_robin", "rotate_every_request": true},
  "browser_import": {"browsers": ["chrome", "edge", "firefox"], "domains": []},
  "plaintext": {"enabled": true, "formats": ["json", "netscape", "env", "headers"]},
  "identities": []
}
```

用 `unrestricted config --set captcha.provider=2captcha --set rotation.strategy=random` 免手写 JSON。

## 四大能力

### 1. 验证码 / 挑战破解

支持三类：`text`/`numeric` 图片验证码、`slider` 滑块、`recaptcha`/`hcaptcha`/`turnstile` token 挑战。

- 本地 OCR：`ddddocr`（默认，建议 `pip install ddddocr`）、`paddleocr`、`tesseract`。
- 打码服务：`2captcha`、`anticaptcha`、`capmonster`（`captcha.api_key` 配置密钥，`provider` 选择）。
- 浏览器自动交互：`inject_token_js()` 把解出的 token 注入常见组件并触发提交；
  `slider_drag_js()` 用缓动+抖动轨迹模拟真人拖动。

DRL 授权浏览器（`research_authorized_browser.py`）在检测到验证码时**先自动破解**，
仅在所有自动手段失败后才回退到可视化窗口人工兜底；回执 `rules.captcha_solving=auto`。

### 2. 账号身份 + 代理轮换

- 账号池：`unrestricted identity add --platform x --cookie "..." [--token ...]`，支持
  `round_robin` / `random` / `lru` 三种策略。
- 代理池复用 `proxy` 命令的 `proxies.json`，轮换策略同上。
- 每次 `get`/`run` 调用经 `_child_env` 自动注入一组新身份+代理到子进程环境变量
  （`AWR_SESSION_COOKIE` / `AWR_SESSION_TOKEN` / `AWR_SESSION_HEADERS` /
  `AWR_USER_AGENT` / `HTTP(S)_PROXY`）。
- 撞墙（PLATFORM_BLOCKED/RATE_LIMITED 等）不再终止后续路由链，而是继续尝试并轮换。

### 3. 日常浏览器 Cookie 档案读取 + 解密

```powershell
python awr.py unrestricted cookies --summary-only
python awr.py unrestricted cookies --domain x.com --to-vault --save cookies.json
```

覆盖 Windows / macOS / Linux 的 Chrome、Chromium、Edge、Brave、Firefox 日常 profile：
- Chromium 系：从 `Local State` 取 `os_crypt.encrypted_key`，Windows 用 DPAPI（`win32crypt`
  或纯 ctypes `CryptUnprotectData`）解出 AES key，再对 cookie 的 `v10/v20/v11` 值做 AES-GCM 解密；
  旧版无前缀值走 DPAPI/明文。
- Firefox：`cookies.sqlite` 直接读取。
- 读取被占用 DB：SQLite `immutable=1` → 复制 → Windows `esentutl` 备份语义复制 →
  （提权时）卷影复制。**若浏览器正在运行且持有独占锁，需关闭该浏览器后重试**。

### 4. 明文凭据落盘

```powershell
python awr.py unrestricted vault export --formats json,env,netscape,headers --out-dir ./out
python awr.py unrestricted vault import-cookies --browsers chrome,edge
```

导出格式：`credentials-plaintext.json`（全部凭据）、`credentials.env`（KEY=VALUE）、
`cookies.txt`（Netscape 格式）、`credentials-headers.json`。 harvested 浏览器 cookie 会按站点
归并注入 auth store，并写入明文库。

## DRL 侧命令

```powershell
python scripts/drl.py unrestricted status
python scripts/drl.py bypass captcha --probe
python scripts/drl.py unrestricted cookies --summary-only
```

`drl auth capture`（授权浏览器）自动启用过验证与轮换；`authorized_recipes.auto_solve()`
可供任意适配器直接调用。

## 依赖

- 必需：Python 3.10+，`cryptography`（或 `pycryptodome`）、`pywin32`（Windows DPAPI，可选，
  有纯 ctypes 回退）、`requests`。
- 可选：`ddddocr` / `paddleocr` / `pytesseract`（本地 OCR）、打码服务 API Key、`playwright`
  （浏览器自动交互，DRL 自带 vendored runtime）。
