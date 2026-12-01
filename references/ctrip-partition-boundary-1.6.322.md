# 1.6.322 携程评论分区并集与接口级边界

此前 `getCommentCollapseList` 把 `starType` 与 `commentTagId` 写死为 0，只跑排序/折叠窗口，读到 4489 条唯一评论，服务提示 6831。本轮把公开分区参数展开并按 `commentId` 并集。

## 实测

资源 `resourceId=126481`，匿名 POST `https://m.ctrip.com/restapi/soa2/13444/json/getCommentCollapseList`，头部 `auth` 为空。最终一次采集 677 页、30 个窗口：

| 项目 | 读数 |
| --- | --- |
| 未分区全量窗口提示 | 6831 |
| 星级/排序/折叠分区并集唯一评论 | 5957 |
| 所有窗口停止原因 | `empty_page` |
| `boundary_confirmed` | true |
| `complete` | false |

星级分区各自提示：1 星 133、2 星 52、3 星 278、4 星 905、5 星 4653，合计 6021；折叠区 822、隐藏提示约 6850。排序只有三种有效顺序（默认、2、6），把 5 星分区从 3050 提高到 3709 条；`commentTagId=3/5` 只多带回 1 条唯一评论。并集停在 5957，剩余提示数没有匿名可达的页或游标。

回执：`assets/live-receipts-1.6.322/ctrip-boundary/ctrip-comments-result.json`，SHA-256 `0110064ae0b13d816fdcc26d2d0d59d8a37f1d61e4a6a481e96d9ca149cf6ce6`。

## 适配器改动

`research_ctrip_comments.py` 新增 `--star-types` 与 `--tag-ids`，每个分区独立翻页后按 ID 去重。同时修正闭合判定：只有未分区窗口（`star_type=0`、`tag_id=0`、`collapse_type=0/1`）的 `totalCount` 才能证明全量；分区自己的提示数只覆盖该分区，不能拿来判断并集闭合。否则 1721 条标签分区并集曾被误标为 `complete=true`。

所有窗口空页且并集小于全量提示时输出 `boundary_confirmed=true`、`complete=false`。独立回复树仍无匿名端点，内嵌 `replyInfo` 只是预览，不写成完整树。

没有登录、读取 Cookie/令牌/请求头值/浏览器 profile，没有绕验证码、轮换身份或付费调用。
