# QQ 频道匿名评论覆盖闭合（1.6.319）

此前把 `GetFeedComments` 返回的 `totalNum=65` 当成「根评总数」，于是 13 条可见根被记成缺口。两篇公开帖子实测表明这个读法错了：`totalNum` 统计的是根评加全部回复。

## 实测

| 帖子 | 根评 | 回复 | 合计 | `totalNum` | `isFinish` | 需要续页的回复 | 每根 `replyCount` 对齐 |
| --- | ---: | ---: | ---: | ---: | --- | ---: | --- |
| `tianshengshop` / `B_a44ffc6a…` | 13 | 52 | 65 | 65 | 1 | 7 根，11 页 RPC | 13/13 |
| `8zzk93el70` / `B_0c47336a…` | 3 | 4 | 7 | 7 | 1 | 0（回复全部内嵌） | 3/3 |

第一篇的 52 条回复由 `GetNextPageReplies` 逐根翻完，每根读数依次是 1、1、5、6、1、9、4、0、7、1、8、8、1，与各自 `replyCount` 完全一致。第二篇不需要续页 RPC，旧版适配器却把「没有续页负载」误报为 `missing_public_request_fields`；现已改为直接保存内嵌回复。

两份原始回执与 SHA-256 在 `assets/live-receipts-1.6.319/qq-channel-coverage/`：

- `main-post/qq-channel-replies-result.json` — `86f59e49f9fb35792521005006091c62b06e39c1d6d71a1123dcce704c669cf2`
- `embedded-post/qq-channel-replies-result.json` — `193b1163cccfd712badb0627584277bf7052e868fcbf5aee9f6adbe9e4cbf936`

## 新增判定

适配器输出三个字段：

- `per_root_reply_hints_matched`：每个根的 `replyCount` 是否等于实际读到的回复数。
- `nodes_read`：根评加回复的实际节点数。
- `coverage_closed`：`nodes_read == totalNum`、`isFinish` 为真、且每根提示都对齐时为真，并附 `coverage_basis` 说明。

1.6.321 起逐项对齐的帖子标 `complete=true`，并在 `complete_basis` 写明范围是这篇帖子的匿名窗口；不推断隐藏、删除或未展示的内容，也不推广到所有频道帖。

## 排除的路径

四种 `rankingType`（0、1、2、3）对同一帖子都返回相同的 13 条根评，不是排序选错。`from=2` 加游标仍是空批次，因此根评续页依然没有匿名端点；但按 `totalNum` 的语义，这 13 条就是全部公开根评。

没有登录、读取 Cookie/令牌/请求头值/浏览器 profile，没有绕验证码、轮换身份或付费调用。
