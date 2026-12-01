# 1.6.366 YouTube 账本视频评论边界

账本 `youtube_reply_tree` 的视频是 `Ke6XX8FHOHM`（NASA Artemis II 动画）。本轮不再假定“803/804 差一条”：实测表明这个视频当前没有可读的公开评论树。

## 实测

- 同一匿名 Innertube 适配器、同一代理出口：账本视频返回 `status=failed`、`unique_comments=0`、`comment_count_hint=null`、1 页、0 失败页；没有根评论或回复可展开。回执 `target-innertube-result.json`，SHA-256 `2240d97bd207b2c7a442ed568df9a245ef76d42778a753af4cd40650a70f1f4d`。
- 对照视频 `LF9sd-2jCoY` 在相同适配器、相同出口下返回 `status=ok`、27 条唯一评论、提示 806、0 失败页。说明本轮不是适配器或出口整体失效。回执 `control-innertube-result.json`，SHA-256 `1b3c3cb7041e870ba45f5fdf7bd560e65ccc10c230739c6320b51d07c18057e2`。
- 账本视频 watch 页 HTTP 200，页面中没有 `commentCount`、`comment-section` 或 `commentsDisabled` 字段，只有站点功能开关里的 `comments` 字样。回执 `watch.html`，SHA-256 `a05d58b9a726aa3da803d0085471809b84d46b04a142c5ae89c0600bc4510bf4`。
- 公开 Invidious 树路线对同一视频返回 `root_fetch_failed`，没有提供独立的根评论样本。回执 `target-invidious-result.json`，SHA-256 `803777e7d6041b28fa68fbe7b692bac33c1a03b4dd988795e003a5ac92a0d7a6`。

## 判定

`boundary_confirmed=true`，`complete=false`。这里没有可闭合的公开 `comment_count_hint`，也没有任何可展开的评论节点；插件不把“零条可读评论”伪装成“完整树已读”。需要精确父子层级的研究应改用有公开评论的视频，并调用 `research_youtube_comments_api.py` + `research_youtube_nested_tree.py`；1.6.325 对 `LF9sd-2jCoY` 已有 806/806 的匿名闭合回执。

本轮没有读取用户 Cookie、令牌、浏览器 profile，没有解题、轮换身份或调用付费接口。代理仅作为调用方提供的匿名出口，端点未写入回执。
