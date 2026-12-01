# Scrapling 全方法必试关卡（1.6.346）

从 1.6.346 起，23 个平台/来源的每一项匿名研究在判定 `complete=true` 或 `boundary_confirmed=true` 之前，必须先跑完本关卡并取得 `scrapling-gate-manifest.json` 中 `gate_passed=true` 的回执。没有这份回执的项只能标 `pending_gate`，不能把工具没试完误写成平台边界。

## 调用

```text
python scripts/research_scrapling_gate.py --item <平台-资源> --url <公开URL> --output-dir <回执目录> [--selector <css>] [--pattern <URL片段>] [--proxy <代理>] [--executable-path <Edge路径>]
```

参数 `--item` 必须对应当前研究项，`--url` 必须是本项实际测试的公开页面或接口。回执目录保留每个方法的原始摘要、SHA-256、截图和 CLI 输出；URL 中的签名、密钥和令牌字段在写入前脱敏。

## 26 个方法及状态

- MCP 17 工具：`make_request`、`browser_fetch_once`、`browser_open`、`browser_fetch`、`session_make_request`、`browser_extract`、`browser_actions`、`browser_evaluate`、`browser_network_requests`、`browser_network_request`、`browser_screenshot`、`browser_observe`、`open_request_session`、`list_sessions`、`close_session`、`browser_save_state`、`browser_load_state`。
- 运行时与 CLI 9 类：默认 Fetcher、指纹 Fetcher、AsyncFetcher、StealthySession（含站点自身网络请求）、Spider、CSS/XPath/文本/正则、`auto_save/retrieve/relocate/find_similar`、`extract get --ai-targeted`、`shell -c`。

每个方法只能留下四种状态：`attempted`（实际调用并保存摘要）、`error`（调用失败，保留异常类型与截断原因）、`not_applicable`（本项缺少前置条件，写明原因）、`policy_skipped`（策略禁止，写明具体理由）。`gate_passed=true` 表示 26 个方法都有明确状态，不表示已读到评论或已达到全量。

`browser_save_state` 与 `browser_load_state` 固定为 `policy_skipped`：它们会写入或恢复 Cookie、localStorage、IndexedDB，违反当前「不登录、不读取 Cookie/令牌/浏览器 profile」的约束。关卡不启用验证码求解或身份轮换；`--skip-browser` 只用于离线测试，真实平台判定不得使用。

## 与其他证据的关系

关卡回答「Scrapling 全方法是否都试过」，不替代平台自己的原始回执、分页/游标闭合、媒体实际读取和事实核验。即使关卡通过，若公众号评论仍为 `ret=-3 no session`、知乎仍是登录页，也只能写 `boundary_confirmed=true, complete=false`。此前 1.6.345 的 33 页文档审计是全局方法说明；每一项研究仍需自己的关卡回执。
