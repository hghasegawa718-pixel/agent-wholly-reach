# 1.6.354 X 首页/关注时间线匿名边界（全方法关卡）

本项继续处理 X 登录后才能读的首页关注时间线，公开对照账号 `@OnePlus`。

## 关卡与路线

`scripts/research_scrapling_gate.py` 在公开阅读器 `https://twitterviewer.app/OnePlus` 上跑满 26 方法：`gate_passed=true`、`missing_methods=[]`。直接对 `https://x.com/OnePlus` 启动同一关卡时，Scrapling 的 curl 后端连续 DNS 解析超时，因此改以公开阅读器作为本项可复现的关卡目标，并把直接 X 的失败单独保存。

阅读器页面渲染后停在「Fetching the post…」。通过页面加载的资源记录可见 `twitterviewer.app/api/e`、`/api/me` 和 `challenges.cloudflare.com/turnstile/v0/api.js`；时间线取数要先过 Turnstile，按匿名研究红线不求解。`/api/me` 匿名返回 `plan=free`、`xAccount=null`，不提供时间线正文。

## 其他公开入口

- `api.fxtwitter.com/OnePlus` 匿名 200，只返回账号元数据（名称、简介、粉丝数、推文数等），没有时间线条目。
- `nitter.net/OnePlus`、`xcancel.com/OnePlus`、`www.sotwe.com/OnePlus` 均超时；`api.vxtwitter.com/OnePlus` 返回 403。
- 阅读器自带的 Twitter API / MCP Server 属于付费或需账号路线，本项不纳入匿名能力。

## 边界

`boundary_confirmed=true`、`complete=false`。没有拿到首页关注流、受保护推文或登录后条目；所有公开回执与哈希在 `assets/live-receipts-1.6.354/x-viewer-timeline-1786/`。不登录、不读 Cookie/令牌/profile、不绕 Turnstile、不轮换身份。
