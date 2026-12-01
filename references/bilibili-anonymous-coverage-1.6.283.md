# B站匿名可达范围与已穷尽边界（1.6.283 复核）

本页汇总 B站各类内容的当前匿名可达范围。结论基于实际回执，不把提示数当成已读条数，所有样本 `complete=false`。用户约束：不登录、不读 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份、不付费调用。

## 动态评论（opus type=11）

- 目标 `1256741885056122905`，oid `411665573`。SSR `comment_id_str=411665573`、`comment_type=11`，只有一种 oid 形式。
- 提示 `all_count=2125`。匿名窗口 1782 根评，根评 `rcount` 之和为 1，即 1783 个可见节点，差 343。
- 已穷尽：mode=0/2/3、ps=10/30/49、`next` 数字分页（72 起为空）、`pagination_str` offset/direction/seek、type=1/12/17、plat=0/1/2、旧版 reply、nohot、非 WBI 主接口（-352）、评论搜索（404）、WBI 楼中楼（404）、普通楼中楼（仅 1 条）、PREV 游标（首页为空）、folder/top 字段（无折叠标记）。
- 浏览器同源上下文显示 `guest_limit=true` 和"登录后查看 2000+ 条评论"遮罩。差额是服务端登录墙。回执 SHA-256 `531e0bf64ceb88e966e05720b85b65b2f113ff6a17632ffe6be549195b6de19e`。

## 视频评论（type=1）

- 视频 `BV1xx411c7mD`（aid=2）当前复核：提示 89779，WBI 双排序 20 页 × ps49 读到 1117 根（mode2 518 + mode3 600，并集增益 599）。回执在 `assets/live-receipts-1.6.283/bilibili-video-union-recheck/bilibili-wbi-union-result.json`。
- 提示数远大于匿名窗口；回复树要单独走 `/x/v2/reply/reply`。`complete=false`。

## 专栏评论与正文

- 文章 7860869：73/73；16246385：70/70；51021310：40 根 + 117 回复 = 157，提示 161。
- 51021310 的 `x/article/view` 本轮带 `web_location=1315875` 返回 `code=0`，标题、摘要、正文 `content`（429 字）和图片地址都可读；1.6.271 的 -509 是当时状态，不是当前障碍。

## 弹幕与媒体

- 弹幕 XML、分段 protobuf、BAS 包、互动命令已由 `research_bilibili_all_layers.py` 合并，样本 `BV12VNceDE4R` 并集 5683 条（提示 10971）。
- 视频本体由 yt-dlp 匿名下载后抽帧，`view_image` 实际读画面、音轨样本和元数据；样本 `BV1L6Hc6nEQK` 209 秒、5.65 MB、4 帧与 contact sheet 已读，见 1.6.250。

## 结论

B站各内容类型的匿名适配器已覆盖：视频搜索、视频/动态/专栏评论、弹幕多层、视频本体读取。剩余差额都来自服务端登录墙、隐藏/删除节点或提示数口径差异，无法用公开匿名接口补全。继续换参数不会改变结果；研究时应直接使用已封装的适配器，并把 `complete=false` 和提示数如实写进结论。