# B站缺口根接口级边界（1.6.298）

1.6.297 双会话稳定并集为 425 节点，当时服务提示 428。复核发现提示数已变成 433：提示数会随服务端计数变动，不是固定可枚举条数，因此差额不能用「还差几条评论」描述。

唯一在根评论层面有差额的是 `av117629809328977` 的 `rcount=1` 根 `324267650736`，楼号游标和页游标都返回 0 个子节点。本轮对它在普通匿名 opener 和站点签发匿名访客会话里各试 7 种请求形状，共 14 次：

- `x/v2/reply/reply`（页码 1）、`x/v2/reply/detail`（`next=0/1/2` 与 rpid 本身）、`x/v2/reply/main`（带 root）在两种会话下都是 `code=0`、0 行；
- `x/v2/reply/wbi/main`（带 root）在两种会话下都是 `code=-403`「访问权限不足」；
- 只有普通会话的 `reply/main` 返回 `all_count=433`，仍只是提示。

原始回执 `assets/live-receipts-1.6.298/bilibili-gap-root-324267650736/bilibili-gap-root-result.json` 保存了每次请求的状态、返回行数、提示数、消息和响应 SHA-256。

结论：该根的 1 条提示回复不在当前匿名可读窗口内；换请求形状和匿名会话都没有增量。结果仍标 `complete=false`，不把提示数当覆盖数。全程不登录、不读用户 Cookie/令牌/browser profile，不绕验证码、不轮换身份、不调用付费服务。

## 1.6.299 补充证据

在 `x/v2/reply/detail` 的返回体里，根评论 `reply_control.sub_reply_entry_text` 明确写着「共1条回复」，`sub_reply_title_text` 写着「相关回复共1条」，但 `root.replies` 长度为 0，`FoldRpids=null`，`folder.has_folded=false`，`invisible=false`。所以这 1 条不是被折叠或标为不可见，而是站点声明存在、匿名 detail 端点不返回正文。

又补测 8 种形状：WBI 签名的 `x/v2/reply/wbi/detail`（带与不带 `mode`）都返回 HTTP 404；`reply/detail` 的 `ps=49`、`next=1000`、`next` 当页游标、`reply/reply` 的 `pn=0`、`next` 当游标都返回 `code=0`、0 行；`mode=4` 在签名和未签名接口都是 `-400 invalid mode`。连同上一轮 14 种，共 22 种匿名请求形状没有带回这条回复。原始回执在 `assets/live-receipts-1.6.299/bilibili-gap-root-extended/`。
