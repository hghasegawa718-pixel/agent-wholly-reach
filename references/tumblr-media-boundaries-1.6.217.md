# Tumblr 公开帖子媒体与两条匿名边界（1.6.217）

## Tumblr 图片突破

规范路径 `https://www.tumblr.com/<blog>/<post_id>/<slug>` 在一次性匿名浏览器里能读到 SSR 正文，也能从公开 DOM 中取到帖子图片。适配器 `scripts/research_tumblr_post_media.py` 收集 `media.tumblr.com` 图片，排除头像和徽章，尝试更大的公开变体；若站点只提供缩略变体，就如实下载缩略图，不伪造原图。图片交给 `research_media_full_read.py` 生成模型可直接查看的 `visual_review` 路径，模型已用 `view_image` 直接查看全部路径。

本次实测帖子：`https://www.tumblr.com/nostalgebraist/682571098666205184/dalle2-comments`。站点只提供 250px 级公开图片，两个大尺寸变体均返回 404；结果如实记录为缩略变体。

- 适配器 SHA-256：`657fdd5e96672c279a588aaeb1b582c5ebddb55bc5c07369bd483ba597e6b828`
- 结果：`assets/live-receipts-1.6.217/tumblr-post-media-adapter-1217b/tumblr-post-media-result.json`，SHA-256 `b7ed06416abfd59660915b86a0531a225d5bf05ed4892ce63b85c2cd6bac4d08`
- 视觉观察：`assets/live-receipts-1.6.217/tumblr-post-media-adapter-1217b/tumblr-visual-observation-1217.json`，SHA-256 `9af9442032c2645784b13a232d1e527e7557796ec54f259d5d05f305457cff05`
- 图片 0：25,433 字节，SHA-256 `cdfa615b5744ac9fde8856342f2b6b5f70a960cfb940c8995aeeab1cd099b2f8`
- 图片 1：20,080 字节，SHA-256 `c9b0325b09ed221e8b2d113cc0c0c1b900f1ffad28b014cc2ee4f8759d6f873a`
- 两张图片均已直接查看：一张是“What the voice is doing”文字截图，另一张是 DALL-E 2/GLIDE 相关的深色主题评论截图。

## 仍然受阻的两条边界

- Reddit 直接 `.json`：一次性匿名浏览器打开公开帖子后，页面上下文请求 `www.reddit.com/r/AskReddit/comments/1xtzyoo/.json?limit=100` 仍返回 HTTP 403，`old.reddit.com` 变体为 `Failed to fetch`。原始回执 `assets/live-receipts-1.6.217/reddit-json-browser-raw.json`，SHA-256 `8111c96b20f622eae7dfdd3f5eb0b61d4d2dde0d71efc54201715c91afb7ef2d`。
- Tumblr 裸 `/post/<id>`：同一匿名浏览器打开 `https://www.tumblr.com/post/832558375726366720` 后跳到 `https://www.tumblr.com/explore/trending`，不能作为帖子正文路径。原始回执 `assets/live-receipts-1.6.217/tumblr-bare-browser-raw.json`，SHA-256 `755b7e728d649d7375a2fbae84a39f66bab2b274d2f2bbd6923416dd1eb0d9ff`；规范路径回执 SHA-256 `6cc06dd0f4fc49d5235ae2be2fc8305545de3153eb02da9481b0c97fab2a4a64`。

## 边界

不登录、不读 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份。图片只是公开帖子 DOM 中的有界样本，`complete=false`；裸路径和 Reddit `.json` 的失败只是当前匿名接口状态，不证明内容不存在。
