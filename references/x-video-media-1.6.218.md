# X 公开视频媒体与微信公众号评论边界（1.6.218）

## X 视频突破

X 帖子的公开视频可以通过 FxTwitter 的公开 status JSON 找到 mp4 变体。适配器 `scripts/research_x_video_media.py` 只按用户给出的公开帖子 ID 请求 `https://api.fxtwitter.com/status/<id>`，从 `media.videos`/`media.all` 中挑出预算内的 mp4，实际下载并交给 `research_media_full_read.py` 提取帧、拼图、AAC 音轨、本地 ASR 和元数据。模型已用 `view_image` 直接查看全部 7 个视觉复核路径。

本次实测帖子：`https://x.com/NASA/status/2111180963661435219`，选择 1080×1920 公开 mp4 变体，6 帧抽样。画面为 NASA Kennedy Space Center 的 MAX POWER 活动宣传、飞行表演、星条涂装飞机和 NASA 片尾标识。

结果只保存 host 与 URL SHA-256；FxTwitter 原始公开 JSON 和视频读取回执单独保存。全程不登录、不读 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份，结果固定 `complete=false`。

- 适配器 SHA-256：`9fb9c51d59262930d5e47c4f40debb4d7879c6c85c9766dc7bfb8b77d8173ccf`
- 结果：`assets/live-receipts-1.6.218/x-video-media-adapter-1218/x-video-media-result.json`，SHA-256 `1fb13f79dd2356c1a792fa2f9b12a6bb05acb27eae383feaa5e62795d195cd9d`
- 视觉观察：`assets/live-receipts-1.6.218/x-video-media-adapter-1218/x-video-visual-observation-1218.json`，SHA-256 `21072288ce8d8d2566ee7c13b548c5258267e61a4e51e3fd32f418cdf65d5eee`

## 微信公众号评论边界复测

一次性匿名浏览器打开已知公开文章 `https://mp.weixin.qq.com/s/hz9JXtJeUPRfUGzfD-pZuA`，页面里 `window.appmsg_token` 为空，评论区显示“评论加载失败，请重试”。页面上下文请求真实脚本路由 `/mp/appmsg_comment?action=getcomment...` 返回 HTTP 200，但正文是“验证”HTML 页面，不是评论 JSON。原始浏览器回执 `assets/live-receipts-1.6.218/wechat-comment-browser-raw.json`，SHA-256 `5c033fef76aea21713301121e3cdbfca68a59917e0bc3b74d1eed97fa13415d8`。这不证明评论不存在，只说明当前匿名接口仍被人机验证挡住；本插件不绕验证码。

## 边界

X 视频是公开变体样本，不代表原始上传或完整评论树；FxTwitter 是公开元数据镜像，不能当作 X 私有 API。微信公众号正文可读，评论仍不可匿名读取。所有样本保持 `complete=false`。
