# 知乎回答评论匿名完整窗口（1.6.148）

旧版 `/api/v4/answers/<id>/comments` 在带上普通页面 `Referer` 与 `x-requested-with: XMLHttpRequest` 后，匿名返回公开评论正文。此前同一回答在没有这两个正常浏览器请求头时返回 403 `need_login`，新版 `comment_v5/answers/<id>/root_comment` 即使带 Referer 仍是 403。这里只增加请求头，没有登录、Cookie、令牌、浏览器 profile，也没有绕验证码或轮换身份。

## 路线

`scripts/research_zhihu_answer_comments.py --url <公开回答URL或ID> --output-dir <目录> [--proxy host:port]`

1. `GET https://www.zhihu.com/api/v4/answers/<id>/comments?offset=0&limit=20&order_by=score`
2. 对每条根评论 `GET https://www.zhihu.com/api/v4/comment_v5/comment/<comment_id>/child_comment?order_by=ts&limit=20&offset=0`

两路都用同一公开回答页 `Referer`。分页只跟随响应自带的同域 `paging.next`，默认最多 20 页；失败或异域跳转停止并记入 `requests.json`。

## 线上回执

回执目录：`assets/live-receipts-1.6.148/zhihu-answer-comments/`

- 回答：`https://www.zhihu.com/answer/2050463219832164626`
- 12 次请求全部 HTTP 200，没有重试。
- 根评提示 `common_counts=11`，实读 11；`paging.is_end=true`。
- 11 个根评论的子评提示合计 `total_counts=2`，实读 2；所有子评分页 `is_end=true`。
- 首次根评响应 SHA-256：`da9f3540ea7f4d1cfeefb3819b6d0ba0244811abf27496cb89327c2f2c54baaa`
- 第一条子评响应 SHA-256：`9c28402876a7ddbe9468f6376e45e9dd7f29a0f2a7ce97e81da61bd39ddf440a`

`requests.json` 只记录 URL、状态、字节数、SHA-256 和时间，不写原始正文；`comments.json` 只写投影字段（id、父 id、正文、作者名、时间、点赞线索、子评计数）。403 响应里的 `session` 跳转值与作者 `url_token` 均不落盘。

## 边界

- 这是当前公开可见评论窗口：隐藏、已删除、审核中和登录后专属内容不在范围内，所以 `complete=false`，即使本次提示数与实读数一致。
- 问题评论与文章评论的其他旧端点在本次探测中仍为 403/404，不推断它们可用。
- 本轮没有读取登录态，也没有把 findings 写成对平台政策的判断。
