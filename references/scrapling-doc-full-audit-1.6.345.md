# Scrapling 官方文档全方法审计与边界（1.6.345）

本页纠正 1.6.344 的说法：那一轮只覆盖了 15 类方法，确实没有用全。此处按 Scrapling 0.5.1 官方文档 snapshot 的 33 个页面补齐 MCP Server、CLI、完整自适应流程、浏览器截图/动作/网络详情、Spider 暂停恢复与多格式导出，并保留匿名实测回执。

## 文档依据与启动方式

官方 MCP 文档列出 17 个工具。本次以 stdio 启动：`python -c "from scrapling.cli import mcp; mcp()"`，握手使用 `protocolVersion=2025-06-18`，`tools/list` 返回 17 个工具。文档索引及每页 SHA-256 在回执 `document-snapshot-index.json`。

CLI 文档的三类能力实际使用：`extract get --ai-targeted` 将公众号文章写成 194 字节 Markdown，`shell -c` 调用内置 `get/page/pages` 返回 `SHELL 200 1 1`。`extract fetch`、`post/put/delete` 属于同类命令的参数变体，不重复对同一边界发请求。

## 实际调用的方法

- MCP 一次性工具：`make_request`、`browser_fetch_once`。
- MCP 会话工具：`open_request_session`、`session_make_request`、`browser_open`、`browser_fetch`、`browser_extract`、`browser_actions`、`browser_evaluate`、`browser_network_requests`、`browser_network_request`、`browser_screenshot`、`browser_observe`、`list_sessions`、`close_session`。
- 浏览器操作：打开真实 Edge 可执行文件，点击 `.sns_write_comment_btn`，等待 2.5 秒，读取 4 个 `appmsg_comment` 请求，并读取 `getcomment` 的响应正文；截图 PNG 与观察帧已留在回执目录。
- 解析：CSS、XPath、文本、正则、`find_similar`、`auto_save`、`retrieve`、`relocate`、`adaptive`。这次完整保存/取回/重定位评论按钮：`direct_count=1`、`stored_bytes=405`、`relocated_count=1`、`adaptive_count=1`、`similar_count=3`。
- Spider：`crawldir` 首次暂停得到 2 项，二次运行从 checkpoint 恢复并完成剩余 2 项；`AutoThrottle` 实际把 `example.com` 延迟从 0.01 调到 0.10 秒；结果导出 JSON、JSONL、CSV、XML，并读取 `stats.to_dict()`。
- 上一轮已用的 Fetcher、AsyncFetcher、指纹模拟、ProxyRotator、HTTP/3、StealthySession、Cloudflare 选项、现有 profile、多会话 Spider 继续保留。

`browser_save_state` 与 `browser_load_state` 没有调用：它们会把 Cookie、localStorage、IndexedDB 写入磁盘或恢复登录态。用户已撤回登录/Cookie 授权，因此这两项记录为按策略跳过，不伪装成已实测。

## 本轮边界

公众号文章正文仍可读；评论接口在三种独立路径上都是同一业务结果：

1. MCP `make_request`：HTTP 200，正文 `ret=-3, errmsg=no session, cookie_count=0`。
2. MCP `open_request_session` + `session_make_request`：同一结果，证明复用 HTTP 会话也不产生匿名 session。
3. MCP Stealthy 浏览器点击评论控件后，站点自身发出 `getcomment/getsegment/getextracomment/getidentitylist` 等请求；`getcomment` 响应正文同样是 `ret=-3, errmsg=no session, cookie_count=0`。

知乎旧证据仍是问题页跳 `/signin`、answers API HTTP 403 `code=40362`。本页不把工具能力缺口换成平台边界：这次确认的是 Scrapling 文档列出的相关能力已正确使用，而匿名公众号评论依旧不可读。

结论：`boundary_confirmed=true`，`complete=false`。不能把公开正文、页面按钮、接口存在或截图当作已取得评论数据。回执与每文件 SHA-256 见 `assets/live-receipts-1.6.345/scrapling-doc-full-audit-1777/manifest.json`。
