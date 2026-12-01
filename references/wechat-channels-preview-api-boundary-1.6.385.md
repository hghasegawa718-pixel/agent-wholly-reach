# 视频号匿名预览 API 边界（1.6.385）

本轮针对 Q5「视频号评论取不到」补的是**能匿名拿到的原件**和**评论交接参数**，没有把媒体转述评论冒充原生评论列表。

## 已实测的匿名接口

公开预览页 `https://channels.weixin.qq.com/finder-preview/pages/sph?id=<sph>` 在加载时会自行发出一次匿名 POST：

```
POST https://channels.weixin.qq.com/finder-preview/api/feed/get_feed_info
     ?_rid=<随机请求ID>&_pageUrl=https%3A%2F%2Fchannels.weixin.qq.com%2Ffinder-preview%2Fpages%2Fsph
Content-Type: application/json
Origin: https://channels.weixin.qq.com
Referer: https://channels.weixin.qq.com/finder-preview/pages/sph?id=<sph>
```

正文只有 `{"baseReq":{"generalToken":""},"shortUri":"<sph>"}`。没有 Cookie、令牌、浏览器 profile 或登录态。2026-11-24 用 `AFWYoXF5Bw` 复核，HTTP 201，`errCode=0`，`data` 内含 `authorInfo.nickname/headImgUrl`、`feedInfo.description/likeCountFmt/commentCountFmt/forwardCountFmt/favCountFmt/coverUrl/createtime/jumpInfo` 和 `sceneInfo.dynamicExportId/commentScene=39/entryScene=64/entryCardType=48/requestScene=0/expiredTime`。签名 CDN 地址的 `token`、`encfilekey` 等查询值不落盘，只保留原始字节哈希和脱敏 URL。

## 评论为什么还是空

公开脚本 `feed.4bbb0c43.js` 与 `mmfinderopenwebapisvr.30a6820f.js` 中没有 comment-list 请求；评论控件构造的是 `WeixinJSBridge.invoke("openFinderView", {extInfo: {action:"openFinderFeed", feedID:dynamicExportId, notGetReleatedList:1, commentScene:39}})`。REA 浏览器场景的网络回执确认：页面加载后只有 `get_feed_info`，没有任何评论列表请求；点击交互元素后 `commentsVisible=false`。

按 `dynamicExportId` 与 `commentScene` 逐一 POST 了 11 个猜测路径（`/feed/get_comment_list`、`/comment/list_comment` 等），全部返回同样的 `{"error":{"name":"ServerError","message":"请求异常"}}`，没有一条评论行。交接参数拼出的 `https://channels.weixin.qq.com/web/pages/feed?eid=...&context_id=...&entrance_id=1019` 实读为「当前微信版本较低」更新外壳，不是评论源。公开的 `wx-finder` 客户端确有 `get_comment_list(export_id)`，但它携带 `Cookie`、`X-WECHAT-UIN`、`_log_finder_id` 和 `scene=7`，属于创作者平台登录路线，本插件不使用。

## 适配器与判定

`research_wechat_channels_preview_api.py` 用标准库复现上述匿名请求，`--probe-comments` 会跑有界的猜测端点并记录每个状态码、响应类别与哈希。结果把元数据与交接参数写入 `metadata` / `handoff`，把实际读到的评论行写入 `comments`。没有评论行时 `comments=[]`、`comment_api_found=false`、`complete=false`。`commentCountFmt` 只是提示，不等于已读条数。媒体文章里的评论截图或转述只能标 `secondary_report`，不能变成原生评论。

回执：`work/ten-questions/q5/receipts/preview-api-live6/`，以及 `channels-rea-network/` 下的 `network-summary.json`、`guessed-endpoints.json`、`webfeed-boundary.json`、`github-recon.json`。

不读 Cookie/令牌/profile，不绕验证码，不轮换身份。
