# 视频号分享链与 MCP 候选复核（1.6.393）

继续遵守：不登录、不读取 Cookie/令牌/浏览器 profile、不发送 Key、不要求用户操作、不绕验证码、不改代理或证书。

`weixin.qq.com/sph/<id>` 在浏览器、Windows 微信 UA 和移动微信 UA 下都只做 301 到 `channels.weixin.qq.com/finder-preview/pages/sph?id=<id>`，Location 里没有 `token` 或 `eid`，所以短链本身不能补足匿名预览 SDK 缺少的凭据。

SocialDataX 的公开 MCP 端点允许未认证 `initialize` 与 `tools/list`，确实暴露 `wechat_get_video_comments_by_url`（输入 `url`、`page_token`）。但未带 Authorization 调用该工具直接返回 `missing_api_key` / `configure_api_key`，要求 Bearer API Key；没有评论行。这个候选归入付费/Key 服务，不计入匿名覆盖。

结论：`comments=[]`、`complete=false`。回执：`work/ten-questions/q5/receipts/share-and-mcp-boundary-1.6.393/receipt.json`，含三种 UA 的跳转记录和 MCP 原始 JSON-RPC 响应。
