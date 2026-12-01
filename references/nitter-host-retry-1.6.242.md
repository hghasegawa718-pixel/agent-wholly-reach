# 匿名 X 搜索换主机重试（1.6.242）

固定出口 `http://127.0.0.1:7890`，不登录、不读取 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份；所有读数 `complete=false`。

上一批在 `nitter.mizuki.st` 触发 404/429 的查询换到另一台已通过 capability readiness 的搜索主机 `nitter.meowing.monster`。`from:Apple`、`from:Baidu`、`from:ByteDance`、`from:Tencent` 仍是 404；`from:SAP` 从 429 变成 HTTP 200，返回 20 条唯一状态，其中 20 条不在此前 1675 条并集里。这些是 2024 年的旧帖，说明镜像窗口与主机缓存有关，每次成功仍然只是有界样本。

26 份新查询回执与包内既有 Nitter 搜索回执离线合并，28 份回执的并集为 1695 条唯一状态；合并没有网络请求，也不代表 X 全量索引。

## 回执

- `assets/live-receipts-1.6.242/nitter-retry-meowing-1642/nitter-search-rss-result.json` SHA-256 `46c7bf09a264f27ea30b6725351a6be5009009c6cf69a1a67f5610ed2e466113`
- `assets/live-receipts-1.6.242/nitter-union-1642/nitter-rss-union.json` SHA-256 `6597139cc31ac65bfa88e65a00afbccdd12133d63af72ec085e28e4e99dc07ed`
