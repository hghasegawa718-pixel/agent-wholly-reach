# 匿名窗口增量（1.6.241）

固定出口 `http://127.0.0.1:7890`，不登录、不读取 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份。所有读数保留 `complete=false`。

## X：新账号搜索新增 80 条唯一状态

在 `nitter.mizuki.st` 搜索 RSS 上分两批各 5 个查询。第一批 `from:Microsoft`、`from:Google`、`from:Amazon`、`from:Nvidia` 分别返回 20、30、23、24 条状态，`from:Apple` 是 404；第二批 `from:Qualcomm` 返回 21 条，`from:SAP` 是 429，`from:Baidu`、`from:ByteDance`、`from:Tencent` 都是 404。失败查询没有当成空结果或成功。

两批共 118 条当次唯一状态，与包内此前 23 份 Nitter 搜索回执合并后，25 份回执的并集为 1675 条唯一状态，其中本轮新增 80 条。并集是离线组合已有有界证据，没有新的网络请求，也不等于 X 全量索引；登录后关注流和受保护推文仍不可读。

## Reddit：直接 RSS 不是匿名突破

针对同一公开帖子，`www.reddit.com/comments/<id>/.rss` 返回 404；`old.reddit.com` 同一路径 HTTP 200 但重定向到 `login/?reason=lor2` 登录页（341897 字节 HTML）；带 subreddit 的路径返回 429。原始字节与 SHA-256 一起打包，只用于说明直接 RSS 路线不可用，不把登录页当成评论正文。

## 回执

- `assets/live-receipts-1.6.241/nitter-handles-a-1641/nitter-search-rss-result.json` SHA-256 `f6e1e6a7426d691b8279b77d598b03ed397aa33f78bfa7604c6c6a3ea45c0125`
- `assets/live-receipts-1.6.241/nitter-handles-b-1641/nitter-search-rss-result.json` SHA-256 `2171e7c9e76d07c8fbbd5fa735d8b450e33b46d1d711f7b17f1132bdda596174`
- `assets/live-receipts-1.6.241/nitter-union-1641/nitter-rss-union.json` SHA-256 `dd874ec0c2669718d5cc78a9bcfa5ab2c27b7b78e80e301baa096a86e0026f24`
- `assets/live-receipts-1.6.241/reddit-rss-boundary-1641/result.json` SHA-256 `f1278f82b178e0997629c38d35925fa1f978d02b2847b8902cfa003f28ad859c`
