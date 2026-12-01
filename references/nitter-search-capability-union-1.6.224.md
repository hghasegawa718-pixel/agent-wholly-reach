# Nitter 搜索 RSS 的能力选路与并集扩展（1.6.224）

1.6.223 已证明 Nitter 的 timeline 与 search 健康状态互不通用。本轮把 `research_nitter_search_rss.py` 接到按能力就绪选路：RSS 固定用公开 feed-reader UA，`--instance auto` 只从 search 能力健康的实例中选择；每个查询仍是一次公开 GET，429、403、挑战页都按接口级边界记录，不重试、不换身份、不读登录态。

## 本轮线上结果

用固定代理匿名读取 3 个搜索健康实例，查询 `OpenAI|Qwen|deep research`：

| 实例 | 成功查询 | 唯一状态 | 备注 |
|---|---:|---:|---|
| nitter.meowing.monster | 3/3 | 76 | 原始 RSS 与哈希已保存 |
| nitter.mizuki.st | 3/3 | 76 | 与上一实例的状态 ID 集合相同 |
| shitter.thepixora.com | 3/3 | 76 | 与上一实例的状态 ID 集合相同 |

这说明这三个实例当前提供的是同一个公开搜索窗口；换实例本身没有扩大覆盖。随后在同一健康实例上追加 `Qwen3|AI agent|deep research tools|Claude`，其中一个查询遇 429 被记为 `RATE_LIMITED`，另外 4 个成功，单批 98 个唯一状态。把四份回执做离线并集得到 **160 个唯一状态**（新批增量 84），仍为 `complete=false`。

## 原始回执

- 三实例同查询回执：`assets/live-receipts-1.6.224/nitter-search-*/nitter-search-rss-result.json`，SHA-256 分别为 `4a122f5c5c2cee0c04269f5ad5a930bef4fb7c63f311a49ca0e132d647b06e84`、`e9c93d17aa548c995257f1f76f50d7539d06861fdad318b93b05a38824a8d7bd`、`73a9c9cfa720347215f2037b1b6f33dab578543576947fbb7824d89b7ac683d5`。
- 额外查询回执：`assets/live-receipts-1.6.224/nitter-search-extra-1224/nitter-search-rss-result.json`，SHA-256 `fc038eab878e2a97a17bafdbecf4cb81386273b1f97604b838a9d4c487caffff`。
- 四回执并集：`assets/live-receipts-1.6.224/nitter-search-union-1224/nitter-rss-union.json`，SHA-256 `df50c5eb35ec5835eacf0022108139ae6f353e12590e87a41c047ecab769d224`，`union_status_count=160`。

## 边界

并集只合并已保存的匿名 RSS 窗口，不能证明隐藏、删除或受保护状态不存在。`from:OpenAI` 的 429 被保留为限流证据而不是重试成功。所有原始 XML、逐查询 JSON、并集和哈希都在同一 assets 目录；没有读取 Cookie、令牌、浏览器 profile 或登录态，没有绕验证码，也没有轮换身份。
