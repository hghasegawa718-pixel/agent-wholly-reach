# Nitter 搜索 RSS 匿名路线上线（1.6.180）

此前记录 `nitter.kareem.one` 搜索 RSS 为 503/404；本轮用同一公开实例复核发现，查询形状决定结果：`from:OpenAI`、`openai lang:en`、`from:elonmusk` 三种 GET 均返回 HTTP 200 与 RSS 正文，分别解析出 20、19、20 条状态，`<guid>` 去重后 **58 条唯一状态**。与发版前包内文本资产中的状态 ID 对比，其中 38 条此前未出现。普通关键词 `openai` 仍可出现 404，其他新实例多为 429、403、451、Gandalf/Anubis 挑战或跳转，不能替代该路线。

| 查询 | HTTP | 字节 | SHA-256 | 条目 |
| --- | --- | --- | --- | --- |
| `from:OpenAI` | 200 | 30791 | `ce2c101dd044b8f0766142ba6f99190f4900d516e7cbd5ae513964a86e0e4981` | 20 |
| `openai lang:en` | 200 | 30755 | `98be170cca31ca762dbf9a9ea0fc8251a6a893f333979bc3b1c1881f2860cfa0` | 19 |
| `from:elonmusk` | 200 | 31453 | `da0f0a060fdd839a581f64746a2b306508ee9afa136864c2862697e5e214f44c` | 20 |

新增并集回执 SHA-256 `21085407e4354f945beaa748023a415a43f33d1fb5b2dd1d52afc2041e65d9b2`。这是第三方公开镜像的有界窗口：每次约 20 条，没有分页游标扩展，实例随时可能限流或下线；结果 `complete=false`，不推断隐藏、删除或受保护状态。全程不登录、不读 Cookie/令牌/profile、不绕验证码、不轮换身份，无自动重试；429 保留为边界。

用法：`python scripts/research_nitter_search_rss_1180.py --output-dir <目录> --queries 'from:OpenAI|openai lang:en|from:elonmusk' --proxy http://127.0.0.1:7890 --pause-seconds 2.0`。