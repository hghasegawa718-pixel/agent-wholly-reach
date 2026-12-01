# YouTube 匿名评论闭合（1.6.325）

适用视频：`LF9sd-2jCoY`，公开 watch 页，匿名 Innertube 访客 web client。没有读取 Cookie 值、令牌、浏览器 profile，没有绕验证码、轮换身份或调用付费接口。

## 实测结果

- 提高默认预算到 `pages=400`、`max-comments=20000`、`max-reply-threads=5000`、`reply-pages=40`，经本机代理实际抓取 183 页，0 失败页。
- 得到 **806 条唯一评论 = 689 根 + 117 回复**，与当前公开 `comment_count_hint=806` 完全一致；`coverage_closed()` 在无失败页且唯一数达到提示时输出 `complete=true`。
- 与 1.5.59 的 804/804 回执比较，新窗口多 3 个 ID、少 1 个 ID，说明扩大回复线程预算确实移动到新的匿名窗口，而不是固定样本。
- 视频媒体也实际取得并审读：公开 360p 视频、元数据、中文字幕轨、AAC 音轨、6 帧和 contact sheet 均保存并附 SHA-256；研究模型逐张查看了画面，记录见 `assets/live-receipts-1.6.325/youtube-media-read/media-review.json`。评论闭合不依赖对媒体的推断。

## 范围

`complete=true` 指匿名公开可达评论语料闭合，等于当前公开提示；隐藏、删除、登录态评论和完整嵌套树的不可见部分不在范围内。公开提示会随站点窗口变化，变化后应重新抓取。

## 回执

- `assets/live-receipts-1.6.325/youtube-comment-closure/youtube-innertube-result.json` SHA-256 `54e99903be34849036597c8da40046ed5917befde7b86affd73cdd33c0633cce`
- `assets/live-receipts-1.6.325/youtube-comment-closure/closure.json` SHA-256 `7f05ccb28b1a1e588dc00de2fc8a8974a2a18173aae0a0faa01d4cefc33ea91b`
