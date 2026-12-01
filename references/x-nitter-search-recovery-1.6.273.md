# 1.6.273 X 匿名搜索路线恢复

此前 X 官方 GraphQL 搜索操作 ID 已找到，但 guest 上下文的 `SearchByRawQuery` 仍返回 404；当前登出前端里发现的 `/1.1/search/typeahead.json` 在官方 API 上同样返回 404。本轮没有把这些失败写成成功，而是重新检查公开 Nitter 镜像的按能力 readiness，发现 search 能力已经恢复。

## 线上结果

新增 `scripts/research_x_nitter_search_recovery.py`：先对公开镜像做 search 能力的新鲜度探测，再从健康实例中选一个读取调用方给出的查询。回执 `assets/live-receipts-1.6.273/x-nitter-search-recovery-1123/x-nitter-search-recovery-result.json`，SHA-256 `7019c124c3e8466bda7d1edca005b368b4da691e9600440c685d91ac7470862e`。

- search 能力健康的实例：`nitter.meowing.monster`、`nitter.mizuki.st`、`nitter.mie.foundation`、`shitter.thepixora.com`。选用第一个。
- 查询 `人工智能` 返回 23 条状态，`AI 芯片` 26 条，`from:OpenAI` 26 条；三查询并集 **75** 个唯一状态 ID。原始 RSS、readiness 结果和搜索结果均保存哈希。
- 中文查询这次直接返回真实 RSS 状态，不再依赖 FxTwitter 中文搜索回退；这补上了此前「中文精确查询未命中时需公开索引回退」的缺口。

## 边界

这是第三方公开镜像的有界窗口，结果仍为 `complete=false`；镜像可用性可能随时变化，所以每次运行都重新做 readiness。受保护推文、登录后关注流和镜像未收录的状态仍不可得。官方 GraphQL 与 REST typeahead 的 404 保持不变，不把镜像结果写成官方搜索权限。全程不登录、不读 Cookie/令牌/profile、不绕验证码、不轮换身份。
