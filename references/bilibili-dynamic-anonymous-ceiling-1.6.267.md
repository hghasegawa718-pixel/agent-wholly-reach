# 1.6.267 B站动态评论匿名窗口边界

用户把调查重点从微信转到 B站动态 / 专栏 / 弹幕。本轮锁定动态评论缺口：页面与接口都提示 `all_count=2125`，此前 WBI 游标窗口只拿到 1782 个根评论。本轮把它做成可复现的公开探测适配器 `scripts/research_bilibili_dynamic_ceiling.py`，在同一动态 `1256741885056122905`（oid `411665573`，`type=11`）上逐项实测。

## 公开依据

- [Bilibili 评论字段说明](https://sessionhu.github.io/2024/03/20/bilibili-API/)：`state=17` 是投稿者可见、其他用户不可见的评论，`state=1` 是删除；`restrict` 字段表示评论受限。公开接口返回的可见评论 `state=0`，提示总数不等于匿名可读条数。
- [Bilibili 评论接口参数整理](https://blog.csdn.net/weixin_45934285/article/details/132430143)：`type=11` 对应动态，`type=17` 对应纯文字动态，`oid`/`dynamic_id` 必须成对匹配；这与本轮 type/oid 试探结果一致。
- [bilibili-API-collect 评论列表文档](https://github.com/Jk969/bilibili-API-collect/blob/HEAD/docs/comment/list.md)：旧版 `/x/v2/reply/main` 已弃用，`WBI` 版本使用 `pagination_str.next_offset`。原仓库已关停，链接只作为历史依据；本轮结论以线上回执为准。

## 线上结果

回执：`assets/live-receipts-1.6.267/bilibili-dynamic-ceiling/dynamic-ceiling-result.json`，SHA-256 `c2ceb8e409706bdd191602e1ec5f75c1cf2973626ea25cbed648aa526f5a7b3b`。原始页和 12 组首屏探测的 JSON 同目录保存。

- 服务端游标窗口：`mode=3, ps=20`，107 页后 `is_end=true` 且无 `next_offset`；`replies/top/top_replies/hots` 合并去重 **1783** 个 rpid（1782 根 + 1 置顶），页面提示仍为 2125。原始响应中 1782 条根评论 `state` 全为 0，没有返回隐藏状态的正文。
- 排序与页大小：`mode=2` 在 `ps=20/30/50` 首屏均返回 0 条根评论；`mode=3` 的 `ps=20` 返回 20 条、`ps=30/50` 返回 30 条，提示总数相同。重复走完整窗口（`ps=30`，71 页）也停在 1782 个根，不能扩窗。
- 类型与参数：type 17 配 rid、type 11/17 配动静态 ID、`dynamic_id` 参数名三种组合分别返回 -404 或 -400；该动态必须用 `type=11, oid=411665573`。
- 其他公开端点：`/x/v2/reply` 每页只回 3 条根和 1 条置顶；`/x/v2/reply/main` 返回 -352；`/x/v2/reply/search` 返回 404。
- 游标改写：把服务端 `next_offset` 的 page 字段改成 108 后重签名，接口返回 200 但 `server_next=2`，即被重置回首页，没有拿到新节点。游标原文不落盘，只保存哈希。

因此，提示数与匿名可读数的差额不能用公开排序、页大小、动态类型或游标改写补齐。它至少包含平台状态过滤（公开文档列出隐藏/删除状态）和已停止返回的历史条目；本轮不把差额写成「未抓取到」的具体正文，也不伪造覆盖。

## 边界

- 结果是 `complete=false`，只代表一个动态上的匿名有界窗口。
- 不登录、不读 Cookie/令牌/profile、不绕验证码、不轮换身份、不付费调用，也没有自动重试。
- 页面提示的 2125 只保留为覆盖线索；1783 是本轮实际读到的唯一 ID 数。
- B站其他三类已单独封装：WBI 视频/专栏/动态类型评论树、分段弹幕、公开 BAS 互动弹幕包；本轮没有改动它们。
