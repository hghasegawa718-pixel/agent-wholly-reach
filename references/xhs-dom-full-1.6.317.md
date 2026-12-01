# 1.6.317 小红书匿名 DOM 深读与图片证据

本轮在同一批新鲜公开笔记上，用一次性匿名浏览器（persist=false）对照现有匿名 API，确认小红书匿名评论的根评窗口边界，并补上评论图片与回复目标的证据提取。

## 新增适配器

`scripts/research_xhs_dom_full.py` 复用插件自带的 CloakBrowser + Playwright 桥，注入更宽泛的 DOM 展开与提取逻辑：

- 同时驱动 `.note-scroller`、最后一个评论的 `scrollIntoView` 和窗口滚动，带停滞计数；
- 展开控件匹配 `button / [role=button] / span / div` 上的「展开 / 更多回复 / 全部回复 / 查看…回复 / 共N条回复」文本，按节点去重后多轮点击；
- 提取根评与楼中楼的 author、text、likes、date、`reply_to` 以及评论图片（排除头像和正文内联图）；
- 根评按元素去重，行按 `(author, text, is_reply, reply_to)` 去重，避免双选择器重复计数；
- URL 与回执中的 `xsec_token` 一律脱敏，回执写盘前检查 live token。

## 实测结果

新鲜笔记由公开 feed 发现，带 `xsec_token`。代理 `http://127.0.0.1:7890`。

- DOM 深读（25 轮滚动、4 轮展开、目标 50 根）：提示 488 条，读到 10 根 + 10 回复 + 2 张评论图片。
- 匿名 API（6 页根、6 页子）：10 根 + 49 子评；根评第 2 页 0 条且 `has_more=false`，根窗口明确到顶。
- 基线 DOM（15 轮滚动 + 展开）：提示 1317 条，10 根 + 10 回复，登录墙可见；两个「展开」按钮点击后回复数不变。

回执目录：`assets/live-receipts-1.6.317/`，逐文件 SHA-256 见 `receipt-manifest.json`。

## 边界

匿名可读窗口仍是 10 根评 + 有界子评；平台提示数（488、1317）是覆盖线索，不是已读条数。页面明示「登录查看全部评论内容」，更深层回复需用户本人会话或平台授权数据接口。所有结果 `complete=false`。不登录、不读取 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份。

DOM 深读额外拿到了评论图片与 `reply_to`，这部分信息此前的 API 适配器不返回；但它没有突破根评数量上限。
