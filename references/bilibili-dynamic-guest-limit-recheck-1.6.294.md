# B站动态评论访客上限复核与关闭（1.6.294）

本轮仍只做 B站。目标动态 `1256741885056122905`（oid `411665573`，评论类型 11）在 2026-11-23 重新匿名复核：

- 同源公开 `reply/subject/description` 返回 `code=0`、`count=2125`、`guest_limit=true`。
- `mode=3` 热门游标走完 71 页，1783 个唯一 rpid，末页 `is_end=true`，`no_next_offset` 停止。
- `mode=2` 时间游标同样走完 71 页，1783 个唯一 rpid，与热门集合完全相同，`mode2_new_ids=0`。
- 追加的 `mode2_empty`、`type=3`、`direction=2`、`seek_rpid` 与旧版 `reply` 探测都没有新增节点，`probe_rows_with_new_ids=0`。
- 页面浏览器探针这次没有找到旧版的登录遮罩文本，结果里 `browser_login_mask=false`；适配器因此保守地把 `anonymous_ceiling_confirmed` 记为 `false`，没有伪造界面证据。

原始回执：`assets/live-receipts-1.6.294/bilibili-dynamic-guest-limit-recheck/bilibili-dynamic-guest-limit-result.json` SHA-256 `f8af081ebd657cfac000577d8ec0d4c23d362552cca938d6ded366a4a2b6663b`。

结论：在当前“不登录、不读 Cookie/令牌/browser profile、不绕验证码、不轮换身份”的前提下，匿名可读窗口就是 1783 个根节点；提示 2125 是服务端 `all_count`，不是已覆盖数。两条排序窗口和全部公开替代探测都收敛到同一集合，剩余部分由 `guest_limit=true` 的登录边界关闭。B站这一项按接口级证据关闭，`complete=false`，不宣称全量评论树。

B站其余子项的本轮状态：动态图片/封面/视频已实际下载并直读；专栏正文与 3 张原图已直读；弹幕 XML 9600 行、WBI/APP 23 段、浏览器分段重建为 7640 条文本/14937 个身份的有界并集；`BV1FDWv6bEGe` 已下载并直读 8 帧、contact sheet 和音轨。没有任何一项被写成全量。
