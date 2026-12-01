# 什么值得买公开评论树全量闭合（1.6.320）

旧回执把 `root_hint=835` 写成缺口，因为当时只翻了 5 页、读到 100 根评。`research_smzdm_comments.py` 的公开游标接口本身支持继续翻页，本轮把同一篇文章翻到游标耗尽，并逐根读完回复。

## 实测

文章 `https://post.smzdm.com/p/apqv7447/`（channel 6），匿名 GET `zhiyou.smzdm.com/web/article/ajax_comment_list`：

| 项目 | 结果 |
| --- | --- |
| `total_root` 提示 / 实际根评 | 835 / 835，43 页 |
| 各根 `child_total` 之和 / 实际回复 | 68 / 68 |
| `total` 提示 / 实际节点 | 903 / 835+68 = 903 |
| `coverage_closed` | true |
| `complete` | true（逐项对齐，范围限于该文章匿名窗口） |

原始回执与 SHA-256：

- `assets/live-receipts-1.6.320/smzdm-full-tree/full-article/smzdm-comments-result.json` — `3f403683307fe882a282ef48502193ba72e87af10db29ae3f558379d514c3b88`
- `assets/live-receipts-1.6.320/smzdm-full-tree/zero-comment-control/smzdm-comments-result.json` — `aebbd8f2174b117b8ce28e3efeb98b99fb88d3b6188495bb6c1c63142ddfe1ca`

对照文章 `a4q4p55w` 没有任何评论，`root_hint=0`。适配器已加 `root_hint > 0` 的守卫，这种空文章不会误报 `coverage_closed=true`。

## 改动

`collect()` 现在输出 `nodes_read`、`coverage_closed` 和 `coverage_basis`。闭合需要同时满足：根评数等于 `total_root`、回复数等于各根 `child_total` 之和、`total` 等于根评加回复。1.6.321 起闭合结果标 `complete=true` 并附 `complete_basis`；服务提示数会随时间变化，折叠或删除条目不在匿名窗口内。

没有登录、读取 Cookie/令牌/请求头值/浏览器 profile，没有绕验证码、轮换身份或付费调用。
