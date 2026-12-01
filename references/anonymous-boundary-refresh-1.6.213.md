# 1.6.213 匿名接口边界刷新：视频号评论目录、淘宝/京东评价旧端点

本轮按“逐项联网搜索并实测”的目标，对三条研究相关缺口补做接口级证据，并把可重跑路径封装为 `scripts/research_anonymous_boundary_refresh_1213.py`。全部为一次性匿名 GET，不登录、不读取 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份、不重试；每条都保存原始字节与 SHA-256，结果 `complete=false`。

## 微信视频号评论

BugPk 公开 API 目录 `https://api.bugpk.com/extend/ajaxApi.php?act=batch_home` 返回 42 个端点，含 `doc-wxsph.html`（微信视频号视频解析），但没有任何评论列表端点；目录里唯一的“评论”命名项是“随机评论”，与视频号无关。`https://api.bugpk.com/doc-wxsph.html` 只登记 `https://api.bugpk.com/api/wxsph` 一个路径；示例响应含 `comment_count=26`，没有评论正文或列表接口。这解释了 1.6.212 已实测的媒体读取为何不能顺带得到评论。

## 淘宝 / 京东评价旧端点

- `https://rate.taobao.com/feedRateList.htm`、`/detailRateList.htm` 匿名返回反自动化外壳：`localStorage.x5referer` 与 `login_jump` 脚本，没有评价正文；Jina 公共阅读器对同一 URL 落到 `login.taobao.com` 登录页。
- `https://club.jd.com/comment/productPageComments.action` 匿名 HTTP 444、`The Request Forbidden`；`https://api.m.jd.com/client.action?functionId=getCommentList` 返回 `{"code":"1","echo":"no access"}`。

这些是接口状态证据，不证明对应内容不存在，只说明当前匿名窗口不可得。平台提示的评价数和评论数仍只是线索。

## 回执

适配器 SHA-256 `c2380c9d177dfe84f3d2dd1f2049a3889f17262de3731212728dd12beda38fde`。结果 `assets/live-receipts-1.6.213/anonymous-boundary-refresh-1213/anonymous-boundary-refresh-1213-result.json`，SHA-256 `838ce4d369d7de3840a4f527e599b4cba40cbde61fd29f8eb09ea48a0b6f58d6`，六条分类全部命中预期。逐条原始字节哈希写在结果 JSON 的 `raw_sha256` 字段，测试会逐个核对。

用法：`python scripts/research_anonymous_boundary_refresh_1213.py --output-dir <新目录> [--proxy http://127.0.0.1:7890]`。输出目录已存在结果文件时拒绝覆盖，保留原回执。
