# 匿名接口窗口刷新（1.6.240）

本轮只使用公开匿名 GET 与临时浏览器页面自身发出的请求；固定出口 `http://127.0.0.1:7890`，不登录、不读取 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份。所有结果都是 `complete=false` 的窗口证据。

## Nitter 仍可做有界 X 搜索

按 capability readiness 独立探测 7 个候选主机：timeline RSS 有 7 个新鲜主机（Reuters canary 最旧约 1.05 小时），search RSS 有 4 个新鲜主机（OpenAI canary 约 6 小时）。`nitter.netbub.com` 搜索仍是 `BOT_CHECK`，`nitter.jaydenha.uk` 为 `RATE_LIMITED`，`nitter.kareem.one` 为 `HTTP_ERROR`，没有把挑战或限流写成可用。
真实查询复核选中 `nitter.mizuki.st`：`from:OpenAI` 返回 26 条唯一状态；`MiroMind AI` 返回 200 但 0 条；`Qwen long writing lang:en` 返回 404。这说明搜索端点可用，但不同查询形状的窗口不稳定，不能从一次成功推断任意查询都有结果，更不能替代登录后关注流或受保护推文。

## Piped 新实例没有可用突破

12 个新候选 Piped API 主机逐一请求公开 comments 路由，`usable=[]`：502、传输错误和一个返回 HTML shell 的 HTTP 200 都没有评论节点。既有 `api.piped.private.coffee` 路线保留；本轮不把失败实例内置为回退。

## JD 评论签名端点仍是明确边界

浏览器观察到公开商品页自己发出的 `getLegoWareDetailComment`：一次空响应，一次 HTTP 403；签名参数在保存前已去敏。直接请求旧 `club.jd.com/productPageComments` 返回 444，`sclub.jd.com` 旧路径返回 404，`api.m.jd.com/client.action` 无 appid 返回缺参提示，补齐 appid 与 body 后返回 `no access` / 403。没有可用匿名评论正文；计数和商品元数据仍不能当评论证据。

## 回执

- `assets/live-receipts-1.6.240/nitter-readiness-16240/result.json` SHA-256 `a2847276250ac645be6c19a207424b8684d2f4395cf48258638723cefbfa91bf`
- `assets/live-receipts-1.6.240/nitter-real-search-16240/nitter-search-rss-result.json` SHA-256 `c56a9f96abb9a3f5efc90d2266d3e7cce4a4f06c8d42842083da171ab03f1a89`
- `assets/live-receipts-1.6.240/piped-new-instance-probe/result.json` SHA-256 `d68eff3d03ab5229a8c3fa9941f82ab2fc5f62f7070d5d318141f6af75da292c`
- `assets/live-receipts-1.6.240/jd-comment-gate-16240/jd-comment-gate-result.json` SHA-256 `57ed806349b8df35cc4503c30adfb5fea49a3bd259a56c757513e346e175b39d`
- `assets/live-receipts-1.6.240/jd-alt-probe-16240/result.json` SHA-256 `9e803249965df39a6565d5e42b38913c13cf00e0550b401e1fa468e9d4ad4f69`
- `assets/live-receipts-1.6.240/jd-alt-probe2-16240/result.json` SHA-256 `4a93231ca76a2c2ebd88e51ace309c7a23209c2c543191cf82bf5be78930bd47`
