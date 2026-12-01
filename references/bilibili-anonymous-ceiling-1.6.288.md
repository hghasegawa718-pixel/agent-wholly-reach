# 1.6.288 B站匿名路线复核与弹幕直读

本版只处理 B站。用户约束保持不变：不登录、不读取 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份、不付费调用。所有结果是匿名公开窗口，`complete=false`。

## 动态评论：匿名窗口已到服务端封顶

目标仍是动态 `1256741885056122905`（oid `411665573`，type 11），提示 `all_count=2125`。

新回执位于 `assets/live-receipts-1.6.288/bilibili-route-ceiling/`，69 个原始文件，总目录清单 SHA-256 `67f460c5966e2fe19ff655029abbc68268c6b6ff048b8a8fd241b2a65881b3b3`。

- **参数是否触发访客限制**：三组 WBI 匿名请求（完全最少参数、当前 `web_location`+`plat`、ps=49）各自走完 71 页，都得到 1782 个唯一根节点、`rcount` 总和 1、`all_count=2125`。三组首屏都没有 `guest_limit` 字段。SHA-256：`a62f8d01…813012`、`880d7032…af735`、`4e711056…e0597`。这说明差额不是插件传参造成的。
- **游标是否被页码卡住**：直接构造 protobuf `next_offset` 跳到 page 71/72/80/100/127/128/200。page 71 正好返回最后 23 条并 `is_end=true`；72 及以上为空，128/200 又从头返回同一批。SHA-256 `43b20851…2590a7c86`。匿名页码窗口确实在 71 结束。
- **mode=1 与 mode=2**：首屏 `replies` 为空但返回很长的 `next_offset`。沿该游标走 71 页后仍得到同一批 1782 个 rpid，与 mode=3 的集合差为 0。SHA-256 `693fe1d2…15ac09a`、`4d7d1d45…b075e29e`。此前未单独验证过 mode=1。
- **rcount=0 的根评是否藏了子回复**：抽样 29 个 `rcount=0` 的根评逐个请求 `/x/v2/reply/reply`，返回子回复 0 条；其中 7 次被服务端 `-352` 风控，未当作空结果。SHA-256 `fe60c81a…e8cda8e8`。
- **其它 oid**：`x/polymer/web-dynamic/v1/detail`、opus detail 在本机匿名签名请求下返回 `-352`；SSR 只暴露一种 `comment_id_str=411665573`、`comment_type=11`。SHA-256 `fc9bdb28…ab12aa`（subject/description）。
- **非 WBI 主接口**：web 默认参数、app Android/iOS 参数都返回 `-352`，没有独立的匿名评论池。

结合 1.6.270 的同源浏览器证据（`guest_limit=true`、“登录后查看 2000+ 条评论”、`没有更多评论`），剩余约 342 条提示差额是站点登录墙或折叠/删除口径，匿名适配器无法补全。继续枚举参数没有意义。

## 弹幕：新增无浏览器直读适配器

`scripts/research_bilibili_danmaku_direct_segments.py` 直接请求公开的 `x/v2/dm/web/seg.so`，逐段读取 protobuf 原文，按消息字节哈希去重，并把每段原文件与 SHA-256 留在回执目录。它不需要浏览器、不读任何 Cookie/令牌，也不使用持久化 profile；遇到 JSON 错误（如 `-352`）会明确记下接口码并停止，不把风控响应当成空弹幕段。

与既有 `research_bilibili_all_layers.py` 的关系：后者用浏览器页面上下文读分段并合并 XML、BAS、互动命令；新适配器是无浏览器的独立复核入口，用于浏览器不可用或需要逐段原文字节的场景。两者都保持 `complete=false`，`stat.danmaku` 只作提示数。

实际回执：`assets/live-receipts-1.6.288/bilibili-danmaku-direct/bilibili-danmaku-direct-result.json`，SHA-256 `6163eda5cf892dbfcdaae2420dc287e25c5adf4d02639715dae7cbee3597780f`。样本 `BV12VNceDE4R`（cid `28221639909`）读到 16 个非空分段、4168 个按字节去重的消息、3653 个唯一文本，提示 12324。第 17 段返回 JSON `code=-352` 风控，适配器明确记下 `stopped_by_api_code=-352` 并停止，不把风控响应当作空段或完整结尾。同一目标在更早一轮直接请求曾读到 11 个非空段、3207 行，说明匿名可见窗口本身有波动；任何一次读数都不写成全量。

## 结论

B站动态、专栏、评论、弹幕、视频本体的匿名适配器都已封装。动态差额已用新证据再次确认是服务端边界；新增的弹幕直读补上了一个此前缺失的无浏览器入口。研究时应把提示数与实际读取数分开写，不能把 1782 个可见节点写成 2125 个已读评论。
