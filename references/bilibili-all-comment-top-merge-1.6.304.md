# B站全部评论适配器置顶容器核查（1.6.304）

1.6.303 发现动态树适配器漏掉 `top_replies` 置顶根。本轮逐个核查 B站 评论适配器：`research_bilibili_article.py`、`research_bilibili_article_wbi_tree.py`、`research_bilibili_dynamic_guest_limit.py`、`research_bilibili_dynamic_ceiling.py`、`research_bilibili_dynamic_comments.py`、`research_bilibili_dynamic_window_recheck.py` 已经读取 `top_replies`；只有 `research_bilibili_dual_cursor_tree.py` 没有。

本版给视频双游标适配器补上同一合并逻辑，并在结果里记录 `top_roots`。对视频 `av117629809328977` 重跑：187 根、楼号游标 231 子、页码游标 238 子、页码独有 7、整树 425，`top_roots=0`，与上一轮独立探测的 `top_ids=0` 一致。这说明本次是结构修复，不改变该目标的读数；对有置顶的视频目标会避免漏根。原始回执 `assets/live-receipts-1.6.304/bilibili-dual-cursor-top-av117629809328977/`。

结果仍标 `complete=false`：提示数 433 不是可枚举条数，两个游标只覆盖当前匿名窗口。全程不登录、不读 Cookie/令牌/browser profile，不绕验证码、不轮换身份、不调用付费服务。
