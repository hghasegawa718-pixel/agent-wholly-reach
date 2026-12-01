# B站专栏正文与媒体直读 1.6.290

`scripts/research_bilibili_article_media.py` 修复了 `x/article/view?id=...` 直接匿名请求
返回 `code=-509 请求过于频繁` 的问题。适配器先正常访问 `https://www.bilibili.com/`，
由站点在内存 cookie jar 中公开下发匿名访客标识 `buvid3`/`b_nut`，再按站点正常流程
请求文章接口。这不读取用户 Cookie、令牌或浏览器 profile，不绕验证码，不轮换身份。
返回 `code=-509` 时保留原始回执并停止，不做自动重试；正常间隔后再次访问可以恢复。

正文优先取 `opus.content.paragraphs` 的文字节点，并把 `summary` 合并进保存的正文，
避免图文专栏把说明写在摘要里而丢失。图片来源包括 `image_urls`、`origin_image_urls`、
`banner_url`、OPUS `para_type=2` 的图片段落和正文 HTML 里的 `img`。每张原图下载后
计算 SHA-256，并以 `visual_review` 绝对路径交给模型直接 `view_image`；OCR 只作补充。

实测回执：`assets/live-receipts-1.6.290/bilibili-article-media/bilibili-article-media-result.json`
SHA-256 `fa4f598313a0d1059ee8cbae891988835acd702e81e4a0182c61817453bc23b4`。
文章 `51021310` 读到标题、作者、摘要、386 字正文和 3 张原图（含两张 1147×2844 的
3DMark 显卡分数表）。模型直接读图得到 Time Spy 2K 分数、RTX 5090D 47487、
RX 9090 XT 30633 等表格信息。匿名访客恢复实测见 `bilibili-article-retry/retry.json`。

结果仍标 `complete=false`：正文和媒体是公开窗口内有界样本，语义由研究者复核。
