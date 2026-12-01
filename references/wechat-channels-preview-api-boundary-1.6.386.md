# 视频号有评论目标的匿名评论边界（1.6.386）

本文件只记录匿名、无登录条件下对**确实有评论**的公开视频号目标所做的实测。上一版曾使用 `AFWYoXF5Bw` 作目标，其 `commentCountFmt` 为 `0`；用零评论目标判断“接口拿不到评论”不成立，已在 1.6.386 中显式标记 `target_has_no_comments_hint`。

## 筛选出的有评论目标

- `AP4xESLlrU`：匿名 `get_feed_info` 返回 HTTP 201、`errCode=0`，作者“愿景篮球”，正文为库里空切内容，`commentCountFmt=35`。
- `A7p5q0EP2O`：同一匿名接口返回 `commentCountFmt=1.2万`，用于高评论量复核。
- 回执：`work/ten-questions/q5/receipts/preview-api-commented-r1/`、`work/ten-questions/q5/receipts/sph-candidate-scan/`。

## Scrapling 全量矩阵结果

对三个入口分别跑完 78 个记录方法（`gate_passed=true`、`missing_methods=[]`）：

1. `AP4xESLlrU` 的公开预览页：`work/ten-questions/q5/receipts/scrapling-full-gate-wechat-channels-commented-r1/`
2. `A7p5q0EP2O` 的 `weixin.qq.com/sph` 短链：`work/ten-questions/q5/receipts/scrapling-full-gate-wechat-channels-high-comments-r1/`
3. `AP4xESLlrU` 的 web feed 交接入口：`work/ten-questions/q5/receipts/scrapling-full-gate-wechat-channels-web-feed-r1/`

逐项检查渲染结果：前两者只出现视频元数据、互动计数和“可扫码前往微信观看此内容”遮罩；第三者跳到“当前微信版本较低，无法使用该功能”更新外壳。没有任何评论行，因此 `comments=[]`、`complete=false`。汇总见 `work/ten-questions/q5/commented-target-gate-review.json`。

## 新协议线索与边界

- 公开仓库 `0x673/wx_channel`：注入脚本从 Vue/Pinia store 采集评论并通过本地 API 保存；依赖视频号 feed 页里的 `window.WXU.API.finderGetCommentDetail`。
- 公开仓库 `3441293738/creatorhub`：`finder_protocol_browser_bootstrap.js` 列出 `/cgi-bin/micromsg-bin/pc_findergetcommentlist` 与 `pc_findergetcommentdetail`；客户端要求 `WeixinJSBridge.invoke` 或 `IlinkJSBridge.invoke`，并调用 `finderH5Auth` 取得 `h5AuthToken`。
- 公开仓库 `ltaoo/wx_channels_download`：同样从原生 Finder 页面模块拦截 `finderGetCommentDetail` / `finderGetCommentList`。

在全新匿名浏览器上下文中读取 `AP4xESLlrU` 预览页：`WeixinJSBridge=undefined`、`IlinkJSBridge=undefined`、`WXU=undefined`。这些协议端点因此不能在“不登录、不读 Cookie/令牌/profile”的条件下调用；它们证明接口存在，而不是证明匿名可达。

## 适配器行为

`research_wechat_channels_preview_api.py` 现在对每条目标记录 `comment_count_hint_raw` 与 `target_has_no_comments_hint`，并在 stdout 摘要中输出计数提示。只有端点真的返回评论行时才写入 `comments` 并置 `complete=true`。11 个猜测评论端点在上述有评论目标上仍返回 0 行，保留原始回执。
