# 微信视频号评论匿名边界（1.6.337）

公开预览页 `channels.weixin.qq.com/finder-preview/pages/sph?id=<id>` 与唯一第一方脚本 `res.wx.qq.com/.../finder-preview/res/assets/feed.4bbb0c43.js` 本轮重新抓取，与 1.6.145 回执逐字节一致。

脚本里的评论动作只做两件事：把 `commentCountFmt` 当计数展示；点击评论时弹「扫码前往微信视频号，查看评论」，然后调用 `window.WeixinJSBridge.invoke("openFinderView", {extInfo: {action:"openFinderFeed", feedID, commentScene}})`。页面和脚本都没有 HTTP 评论列表端点。

`boundary_confirmed=true`，`complete=false`。视频号评论只能在微信客户端内查看；本页不说明客户端内接口行为。原始回执：`assets/live-receipts-1.6.337/wechat-channels-comment-boundary-1738/manifest.json`。
