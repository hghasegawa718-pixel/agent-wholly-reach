# 1.6.281 B站动态访客上限的接口路线穷尽

1.6.270 已经证明同一动态（动态 `1256741885056122905`，oid `411665573`，`type=11`）的游标窗口停在 1782 根 + 1 置顶，共 1783 个唯一节点，站点声明提示 2125，并在浏览器同源上下文里返回 `guest_limit=true`、`登录后查看 2000+ 条评论`。本版继续锁定同一 oid，把此前没测过的匿名接口路线全部走完，确认差额不是某个接口参数选错造成的。

## 新增证据

回执：`assets/live-receipts-1.6.281/bilibili-guest-limit-routes/bilibili-guest-limit-routes-result.json`，SHA-256 `cdd2c9b4d5dd41b79f8af9d0cfe30542c000cbabb91fa6ce0fa18563e4dede80`。同目录按变体保存了原始响应、HTTP 状态和 SHA-256。适配器 `scripts/research_bilibili_guest_limit_routes.py` 只发只读匿名请求。

基线：WBI 主接口 `type=11, mode=3, ps=30` 返回 `code=0`、`all_count=2125`、首屏 30 条。

- **评论 type 变体**：`type=17`、`type=12` 返回 `-404 评论区不存在`；`type=1`（视频类型）返回 `code=0` 但没有任何节点。type=11 是动态评论唯一有效类型，排除"类型选错"。
- **评论搜索接口** `/x/v2/reply/search`：HTTP 404，接口对匿名不可用，无法按关键词捞取窗口外节点。
- **app 端 plat**：`plat=0`、`plat=2` 与主接口 `plat=1` 结果一致，仍是 `all_count=2125`、首屏 30 条，没有独立窗口。
- **其他 mode**：`mode=2` 返回 `code=0` 但首屏无节点；`mode=4/5/6` 返回 `-400`，都不产生新节点。
- **非 WBI 主接口** `/x/v2/reply/main`：返回 `code=-352` 风控，匿名不可用。
- **旧版接口 `nohot=0/1`**：`code=0` 但无节点。
- **子回复接口** `/x/v2/reply/reply`：对可见根 rpid 返回 0 条，不提供窗口外内容。

所有变体 `crossed_guest_limit=[]`，没有任何一个返回超过基线窗口的节点或更大的提示数。

## 一个需要注意的观测细节

HTTP 直连的 `subject/description` 在本轮返回 `guest_limit=null`；1.6.270 记录中 `guest_limit=true` 是在匿名浏览器的同源上下文里才出现的字段。两者不矛盾：该布尔字段依赖站点上下文，脚本不读或导出 Cookie 值，所以本版据实记录 HTTP 路径的 `null`，浏览器证据仍以 1.6.270 为准。提示数 `count=2125` 两种路径都返回。

## 结论与边界

差额约 342 条由站点级登录墙关闭，且不是接口参数、类型、排序、分页或客户端标记选错。适配器输出 `complete=false`；`hint=2125` 只作覆盖线索，1783 是本轮及 1.6.270 实际读到的唯一 ID 数。

不登录、不读 Cookie/令牌/profile、不绕验证码、不轮换身份、不付费调用。需要剩余评论时只能由平台授权接口或用户本人在正常会话查看，插件不伪装这部分覆盖。
