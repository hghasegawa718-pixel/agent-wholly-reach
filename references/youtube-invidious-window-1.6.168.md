# YouTube Invidious 父子树窗口扩展（1.6.168）

`api.invidious.io` 实例清单在当前代理下 TLS EOF；改为直接探测公开实例。12 个候选中 `inv.nadeko.net` 的 `GET /api/v1/comments/dQw4w9WgXcQ` 返回 JSON，含 `comments`、`replies.continuation` 和根 `continuation`；`yewtu.be` 返回真人验证外壳，其余 SSL/5xx。实例回执 SHA-256 `755baa1c5984499d85daae8190a06bb48b273ff533d9dc4e57034d58e87e7154`。该实例已是 `research_youtube_invidious_tree.py` 的默认实例，无需改默认参数。

固定匿名代理下两次有界读取：

- 浅跑（root-pages 10、max-roots 200、max-reply-pages 5）：243 节点，其中 21 个此前未入包。回执 SHA-256 `0c8b646347e46b05da6e8b7bd77ef5c4f726c03da6c69b4809b08af7e419e0f5`。
- 深跑（root-pages 50、max-roots 1000、max-reply-pages 80）：37 个根页、720 个唯一根、1 个回复页后 `rate_limited`；422 个 ID 不在既有 901 节点树中。回执 SHA-256 `0931196317a4a80d7925542a3e24c967c947e362bead0ad9ecfc352e13921d79`。

新增 `scripts/research_youtube_invidious_union.py`，按评论 ID 合并三份回执，得到 **1325** 个唯一节点，较 901 节点基线新增 **424** 个；并集回执 SHA-256 `db9c89f8490dc43c3e2e2c39c9aefc765a140264cba0d2d02e20f4d50543bba1`。提示总数为 2462453，只作覆盖线索；深跑被限流，回复层级只取到 43 条父子边中的少量新增，结果 `complete=false`。

不登录、不读用户 Cookie/令牌/profile、不绕验证码、不轮换身份；Invidious 是第三方前端，实例状态和游标随时可能变化。
