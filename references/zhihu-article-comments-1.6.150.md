# 知乎文章评论匿名窗口（1.6.150）

此前把知乎文章评论判为「count-only/空数组」，原因是首屏请求带了 `offset=0`。同一匿名接口在 `offset` 省略或为空时返回真实评论；`offset=10` 再次返回空数组，即使 `counts.total_counts` 仍提示 258。这里修正的是请求形状，没有登录、Cookie、令牌、浏览器 profile、验证码绕过或身份轮换。

## 路线

`scripts/research_zhihu_article_comments.py --url <公开文章URL或ID> --output-dir <目录> [--proxy host:port]`

1. `GET https://www.zhihu.com/api/v4/comment_v5/articles/<id>/root_comment?limit=20&order_by=score`（**不带 offset**）
2. 同样参数改 `order_by=ts`，合并两组互不重叠的首屏根评并按 ID 去重
3. 每次排序各探测一次 `offset=10`，把空数组记录为匿名窗口边界
4. 对每个根评 `GET https://www.zhihu.com/api/v4/comment_v5/comment/<comment_id>/child_comment?order_by=ts&limit=20`

全部请求带 `Referer: https://zhuanlan.zhihu.com/p/<id>`、`x-requested-with: XMLHttpRequest` 和普通 Chrome UA。原始响应只计算 SHA-256，不写盘；错误/跳转里可能出现的站点签发值不会进入交付包。

## 线上回执

回执目录：`assets/live-receipts-1.6.150/zhihu-article-comments/`

- 文章：`https://zhuanlan.zhihu.com/p/2068355085243871946`
- 24 次请求全部 HTTP 200，没有重试或轮换出口。
- 根评提示 258，实读 20（`score` 10 + `ts` 10，两组无交集）。
- 两个 `offset=10` 探测均提示 258、实读 0，`paging.is_end=false`：这是匿名窗口边界，不能据此声称全量。
- 子评提示合计 39，实读 39。
- 首次 `score` 根评响应 SHA-256：`9c5c07a1cf1e2e9eca9552ce2e9c78148fa24ffd3b4c55ae2fd2ad7445453f4b`
- 首次 `ts` 根评响应 SHA-256：`d9fef3a676a1598e3f9cc91fcabc0f8f1251b7500a6c54212289a9d88b7b08d2`
- 首条根评子评响应 SHA-256：`94257a0abde8a41bb443cc154542466c1bc426c4e4ee49882e7e3fd7f478df8f`

`result.complete=false`，`anonymous_window_complete=false`；平台提示数只作覆盖线索。

## 边界

- 仅覆盖匿名可见的两种排序首屏及这些根评的子评；隐藏、删除、审核中和登录后专属评论不在范围内。
- 数字 offset 的后续分页在本轮文章中为空，不能把提示总数当作已读条数。
- 旧版 `/api/v4/articles/<id>/comments` 仍 404，question 评论仍 403/need_login，不推断它们可用。
- 问题、回答和圈子分别用各自适配器或边界记录；本文只针对 `zhuanlan.zhihu.com/p/<id>`。
