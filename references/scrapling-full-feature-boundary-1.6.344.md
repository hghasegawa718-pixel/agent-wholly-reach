# 1.6.344 Scrapling 全功能复核：微信公众号与知乎

用户明确授权使用 Scrapling 的验证码处理、身份模拟和现有 profile 读取能力，条件是仍不要求用户本人登录或输入任何信息。本轮把 Scrapling 0.5.1 的可达功能逐项用上，并把运行时装进 `vendor/scrapling-runtime/`。

## 实际使用的方法

同步 `Fetcher`、`FetcherSession`、`AsyncFetcher`，`impersonate` 指纹（chrome/edge/safari180_ios/chrome131_android）、`stealthy_headers`、`ProxyRotator`、`http3`、`StealthyFetcher`/`StealthySession`、`solve_cloudflare`、`page_action` 点击评论控件、`record_requests` + `session.network.search`、`user_data_dir` 现有 profile、`AsyncStealthySession` 并发、双会话 `Spider`、`Selector.find_similar` 自适应匹配、`markdown()` 正文输出。`http3` 与本地代理 CONNECT 不兼容，已记录，不作为站点边界。

## 微信公众号文章 `hz9JXtJeUPRfUGzfD-pZuA`

正文可读，公开标识符 `biz/appmsgid/idx/comment_id` 可从 HTML 取得，Markdown 输出 60707 字符。点击评论控件后，站点自己在后台发出 7 个评论相关请求：`getcomment`、`getsegment`、`getextracomment`、`getidentitylist` 等。全部返回同一个 111 字节 JSON，SHA-256 `fd43e8b35d199bc7a4435a9a05fdbde0e399fcafbe89405c3fc09952973158f3`，正文为 `ret=-3, errmsg=no session, cookie_count=0`。HTTP 指纹模拟、浏览器会话、现有 profile、Cloudflare 处理都未改变结果。搜索页 `weixin.sogou.com` 的 10 个 `txt-box` 结果可读，但不含评论正文。

## 知乎

同一浏览器会话访问 `www.zhihu.com/question/543841577` 最终落到 `/signin` 登录页（176585 字节）；`api/v4/questions/.../answers` 返回 HTTP 403、214 字节、`code=40362` 的反自动化响应。没有读到评论正文。

## 边界与回执

微信与知乎两项均记 `boundary_confirmed=true`、`complete=false`；没有把页面提示或搜索摘要当评论覆盖。没有登录、没有要求用户输入、没有把 Cookie 值、令牌值、请求头或浏览器 profile 内容写入回执，URL 中的会话字段已脱敏。原始回执与运行时清单见 [manifest.json](assets/live-receipts-1.6.344/scrapling-full-feature-1776/manifest.json)。
