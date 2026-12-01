# YouTube Piped 匿名评论树扩窗（1.6.170）

现有 Invidious 五源并集停在 1608 节点。本轮按公开 Piped 实例清单直接探测 16 个匿名 API 入口：固定代理下 `api.piped.private.coffee` 与 `pipedapi.ducks.party` 的 `GET /comments/dQw4w9WgXcQ` 返回 HTTP 200、20 条评论与顶层 `nextpage`，其余多为 SSL 错误、502、404、超时或挑战页。实例探测回执 SHA-256 `ebe1170b0101edfa5e11f2bc418cd0c3b11b0e349821c9a1df7a5ddb304cb4e3`。

分页接口级验证：

- 根翻页：`GET /comments/{video_id}?nextpage=<token>`，两实例均返回下一页 20 条评论。POST 路由均 404。
- 回复页：`GET /nextpage/comments/{video_id}?nextpage=<repliesPage>`，两实例均返回 10 条回复；其他 POST/GET 候选均 404。
- 探测结果只登记路径、状态、条数与 token 的 SHA-256 和长度；URL 中的 continuation 值已从证据文件移除。分页回执 SHA-256 `73ab157e5b90833eea6555da32e96b160b79b171fbbd021519422bcdf3b50055`，回复页回执 SHA-256 `87e278514bdb31d1b4eb98c4d59e878b65dd8587ddb7e21bf94f33b801d0fcdd`。

有界实测：

- 小预算（4 根页、5 回复页）：23 个唯一根、66 个唯一节点、43 条父子边，SHA-256 `4bcf26d1c7dffbefba3ee9cd9bc43abbf4fd2113c5093ef671e0230e3f1d76f4`。
- 大预算（31 根页预算、200 回复页预算）：实际 7 个根页后 `repeated_nextpage`，24 个唯一根、40 个回复页、1015 个唯一节点、991 条父子边，SHA-256 `dd957cdff0cd9dd0fdc8b97c28b082ffbb39de644835ecf79556719dd2a92723`。Piped 的根窗口只循环出 24 个唯一根，但每个根的回复页显著扩大覆盖。
- 与五份既有回执按评论 ID 并集：**2423** 个唯一节点，比 1.6.169 的 1608 新增 **815**，比 901 节点基线新增 1522。并集回执 SHA-256 `f38d7999b74002a1f6be732503a60ec648b27bc365cf4b93dd45d24e22576ae5`。

可复用命令：

```
python scripts/research_youtube_piped_tree.py --video-id dQw4w9WgXcQ --instance api.piped.private.coffee --root-pages 30 --max-roots 3000 --max-reply-pages 200 --max-reply-pages-per-root 2 --pace 0.03 --output-dir <目录> --proxy http://127.0.0.1:7890
python scripts/research_youtube_invidious_union.py --sources <基线> <1.6.168 浅跑> <1.6.168 深跑> <1.6.169 主跑> <1.6.169 限流跑> <本轮 Piped 深跑> --output-dir <目录>
```

`commentCount` 提示约 246 万，只能当覆盖线索；所有结果 `complete=false`。`nextpage` 和 `repliesPage` 只在内存使用，落盘前替换为 SHA-256 与长度。不登录、不读 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份或出口；第三方 Piped 实例随时可能消失或改变。
