# 1.6.315 X 多镜像搜索并集与镜像重叠边界

单实例 Nitter 搜索适配器只能读一个健康镜像。新增 `scripts/research_x_nitter_search_union.py`：先按 search 能力做新鲜度探测，再把相同查询发给最多 4 个当前健康镜像，按状态 ID 去重并保留每份原始 RSS、每次 readiness 和并集结果的 SHA-256。全程匿名，不登录、不读 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份、不自动重试；结果固定 `complete=false`。

## 线上结果

固定出口 `http://127.0.0.1:7890`，镜像：`nitter.meowing.monster`、`nitter.mizuki.st`、`nitter.mie.foundation`、`shitter.thepixora.com`。

- 查询 `OpenAI|deep research`：四个镜像各 52 条，并集仍是 **52** 条。原始 RSS 字节因镜像渲染不同而不完全相同，但状态 ID 集合一致。
- 查询 `人工智能|from:OpenAI|Qwen`：四个镜像各 74 条，第三个镜像另贡献 3 条，并集 **77** 条；另有 3 条只出现在其余三个镜像而不在第三个镜像。说明镜像大部分重复，偶尔出现各自独立的有界窗口。

这些并集仍只是第三方镜像窗口，不是 X 全量索引。多镜像可做冗余与增量检查，不能把不同镜像的同一状态重复计数。

## 回执

- `assets/live-receipts-1.6.315/x-nitter-search-union-a/x-nitter-search-union-result.json` SHA-256 `09fdf3cbf3523bebd4edf21d2ffc1b26bfaf9ecb2e79b8a3fd0d0ee89a1bf219`
- `assets/live-receipts-1.6.315/x-nitter-search-union-b/x-nitter-search-union-result.json` SHA-256 `3cd3393060587df3de9b6329d536515c0f514f502623f799f0484f844f35a64c`

## 边界

- 镜像可用性随时变化，适配器每次都重新做 readiness，不内置固定健康列表。
- 同一状态在多个镜像出现时只在并集中记一次，`seen_in` 保留来源镜像列表。
- 中文查询和英文查询都直接走公开 RSS，不再依赖 FxTwitter 回退；受保护推文与登录后关注流仍不可读。
- 媒体只来自回执中实际出现的公开 URL；本轮两个查询未产生新的视频文件，原有强制媒体读取规则不变。

