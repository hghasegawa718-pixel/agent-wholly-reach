# Reddit 匿名直连与 RSS 边界（1.6.149）

本页记录对同一公开 Reddit 帖子 `https://www.reddit.com/r/ArtificialInteligence/comments/1khbx7l/` 的九个匿名 GET。此前归档服务（Arctic Shift、PullPush）与公共查看器能读到有界样本，但直接 JSON 在当前出口一直失败；这里给出本轮接口级证据，不把失败写成可用路线。

## 结果

| 入口 | 本轮结果 |
| --- | --- |
| `www.reddit.com/.../1khbx7l.json?raw_json=1` | HTTP 403，189,908 字节网络安全挑战 HTML，无 JSON 评论 |
| `api.reddit.com/comments/1khbx7l?raw_json=1` | HTTP 403，同一挑战 HTML |
| `www.reddit.com/comments/1khbx7l.json` | HTTP 403，同一挑战 HTML |
| `old.reddit.com/.../1khbx7l.json` | HTTP 200，但最终 URL 是 `old.reddit.com/login?reason=lor2&dest=...`，登录外壳 |
| `www.reddit.com/.../1khbx7l/.rss` | HTTP 404，Atom `Not Found` |
| 无斜杠 `.rss?limit=100`、`rss.reddit.com` 主机、单条评论 `.rss` | 三次均 HTTP 429、空正文；没有重试 |
| 追加 `limit=500&api_type=json` 的 JSON | HTTP 403，同一挑战 HTML |

九个响应按端点各发一次，没有重试、登录、Cookie、令牌、浏览器 profile、验证码处理或身份/出口轮换。403 正文可能带站点状态值，因此**只打包状态、字节数、SHA-256 和分类**，不打包原始 HTML。

回执：`assets/live-receipts-1.6.149/reddit-direct-boundary/result.json`。`www/api/short/oauthless` 四个 403 响应 SHA-256 均为 `13bcba13bd1bad5aace04e8a76880b710337a8d595224967e874401832cc203c`；`old` 登录外壳为 `fe59095361b10f4189e427735d25dbe6fba1564c4b74feeb560ccb447b4d0461`；404 空 feed 为 `53afd92ed22e11653065529eeea5b51bf8a0b169103fb17264dbe427a7fa42f9`；429 响应为空正文哈希 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`。

## 边界

这只覆盖本轮这九个公开入口和当前出口，不推断其他归档服务、授权 API 或登录态的能力。已有归档并集仍是快照、不是实时全量树；结果继续标 `complete=false`。
