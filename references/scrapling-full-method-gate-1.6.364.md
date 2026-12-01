# 1.6.364 Scrapling 全方法必试关卡

用户要求未成功项目不预先挑路线，因此 `scripts/research_scrapling_full_gate.py` 在旧 26 方法关卡之上扩到 78 项。旧脚本继续保留兼容回执；新脚本的 `scrapling-full-gate-manifest.json` 才是本版起判定 `complete=true` / `boundary_confirmed=true` 的必需证据。

## 覆盖的方法族

- MCP 17 个工具：请求、一次性浏览器、持久浏览器会话、快照提取、动作、JS 求值、网络请求与响应、截图、观察、会话列举和关闭，以及按匿名策略跳过的状态保存/加载。
- 静态与异步 Fetcher：GET/POST/PUT/DELETE，指纹模拟、stealth headers、代理 rotator。
- 隐身 Fetcher 与会话：`fetch`、`async_fetch`、`StealthySession`、`AsyncStealthySession`、新上下文的 `RemoteSession` / `AsyncRemoteSession`。
- Selector：`css`、`xpath`、文本、正则、条件过滤、相似元素、全文、选择器生成、auto_save/retrieve/relocate、Markdown。
- Spider：`start`、`stream`、`crawldir` 暂停恢复、AutoThrottle、robots.txt、开发模式、阻断重试、LinkExtractor、SessionManager、七种模板，以及 JSON/JSONL/CSV/XML 导出。
- CLI：`extract get` 的 HTML/文本/Markdown 输出、`fetch`、`post`、`put`、`delete` 和 shell。

## 边界

写类 HTTP 动词、Spider 模板和远程会话统一指向一次性本机 fixture，避免把研究工具变成对第三方站点的写操作；读取类请求指向研究目标。远程浏览器使用全新临时配置目录，不读取用户 profile。

`browser_save_state` 与 `browser_load_state` 固定 `policy_skipped`；没有登录、Cookie/令牌/profile 读取，没有验证码求解或身份轮换。代理只作为调用方传入的匿名出口， manifest 与摘要中写 `<PROXY_ENDPOINT_REDACTED>`，不落具体端点。

`gate_passed=true` 只表示 78 项方法都有明确状态（attempted/error/not_applicable/policy_skipped），不代表目标平台数据完整。`error` 也是已尝试的真实状态：它说明该方法在当前目标或环境下失败，不能改写成平台已确认边界，也不能据此伪造内容。平台覆盖仍按真实回执判定 `complete`。

## 本轮账本

`work/social-v130/unsuccessful-items-1796.json` 从现有 `complete=false` / `boundary_confirmed=true` 回执与平台目标整理出 26 项，逐项完整跑 gate。每项有独立目录、日志、78 个方法记录和 SHA-256；不因为某条路线“看起来没用”而在下一项跳过。
