# 抖音两层公开回复树闭合（1.6.327）

适用视频 `7387714210857372940`、父评论 `7389145149521085194`。使用公开免密钥 a_bogus 签名服务和匿名浏览器上下文；不登录，不读取 Cookie 值、令牌、浏览器 profile，不绕验证码，不轮换身份。

## 实测结果

- 根回复页 HTTP 200、`status_code=0`，提示 6 条、实际返回 6 条、`has_more=0`，页面完整。
- 对返回的 6 个子评论逐一查询同一公开端点：全部 HTTP 200、`status_code=0`、提示 0、返回 0、`has_more=0`。
- 新增 `scripts/research_douyin_reply_tree_sfkj.py` 把“根窗口完整 + 所有下一层窗口干净为空”作为闭合条件，输出 `complete=true`，树节点数 6。
- 同一视频也通过站点自身的签名 mp4 源实际下载并通过媒体读取器抽出 4 帧、contact sheet、AAC 音轨和 15 秒本地转写；研究模型逐张查看了画面，内容是客舱内关于充电宝与锂电池乘机规则的提示。

## 范围

闭合只针对该父评论下的两层公开回复树。其他父评论、隐藏评论、需要登录的更深层以及站点计数漂移不在范围内；第三方签名服务格式变化后需重新实测。

## 回执

- `assets/live-receipts-1.6.327/douyin-reply-tree-1728/closure.json` SHA-256 `92f16df05f9d621a9258808305aedd6e8fcd95f3b8ae77a733ce54a032cfe1d2`
- `assets/live-receipts-1.6.327/douyin-video-review-1728/media-review.json` SHA-256 `0cf8bb1ce618c76c3a83310ed9de292adf876f02de35936441fc3a4e0954aa67`
