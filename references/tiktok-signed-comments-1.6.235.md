# TikTok 匿名签名评论/回复路线（1.6.235）

本轮新增一条 keyless、固定出口的 TikTok 公开评论/回复路线，来源是 MIT 项目 `omkarcloud/tiktok-scraper`（commit `127209e86ae663e2427baf171b8f92933fa12d02`）。插件只保留其传输与签名模块，放在 `assets/vendor/omkar-tiktok-scraper-1.0/`，许可证与来源说明同目录。该项目的纯 Python 签名器复现 TikTok 页面为公开 `/api/*` 请求追加的 `X-Dynosaur`、`msToken`、`X-Bogus`、`X-Gnarly` 参数；适配器不读取用户登录态，不读取 Cookie、令牌或浏览器 profile，不绕验证码，不轮换身份或出口，只使用调用方明确给出的一个固定代理。

## 实测

- 测试视频：`7304809083817774382`。
- 直连（无代理）同一签名端点：`TikTokUpstreamError`，curl 连接 `www.tiktok.com:443` 超时约 21 秒；回执 `assets/live-receipts-1.6.235/tiktok-signed-comments-16235/direct-boundary.json`，SHA-256 `627616092f49c7170a5061a0012b2dc1607924f6f42da5074b77f53b459a66ee`。
- 固定本机代理 `http://127.0.0.1:7890` 后：平台提示 2947 条评论，匿名签名接口读到 431 条唯一根评（9 页，最后一页游标耗尽），24 个带回复提示的根下读到 76 条唯一回复（25 页），0 个回复页错误。
- 与既有 `live-receipts-1.6.157/tiktok-direct-replies-full` 的 188 条唯一回复相比，新增 14 条真实回复节点。根评仍是有界窗口，没有写成全量。
- 结果：`assets/live-receipts-1.6.235/tiktok-signed-comments-16235/result.json`，SHA-256 `fcd861fccf6cfb47c267670c663f2952ce9f87ecef3c151cc548fa409c111541`。
- 分页原文投影：`pages.ndjson`，SHA-256 `ef895df967a1434d0815b2c230fae2c7fe2ed062ba856fe487d43e0a2914c035`。签名查询参数、站点会话值、代理凭据和 Cookie 都不写入回执。
- 适配器 SHA-256 `d9bd60b1316d14a49d5963377256287124c16c53d58f5a22b1421859599e6d3d`；随包签名器聚合 SHA-256 `abe57119b186a6faa4593a611de98aa62ae0fbef5b4cc51c7102519444be9e9a`。

## 边界

平台 `total`（本例 2947）只是提示数；匿名窗口在第 9 页结束，未覆盖的评论和更深层 `reply-to-reply` 仍未知。所有结果保持 `complete=false`。该路线只扩展公开可见的评论与一层子回复，不改变 Instagram、X 关注流、微博深层评论等登录墙边界。视频本身仍由既有 `research_video_ytdlp.py` 与 `research_media_full_read.py` 完成下载、抽帧、音轨、字幕和直接观看，不把评论文本当成视频信息。

