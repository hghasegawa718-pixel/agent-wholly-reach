# Instagram 公开 Reel 视频完整媒体读取（1.6.219）

匿名公开 embed 页 `https://www.instagram.com/p/<shortcode>/embed/captioned/` 的 relay 数据里带有 `video_url` 签名 CDN 直链。`research_instagram_video_media.py` 解析该字段、实际下载 mp4，再交给 `research_media_full_read.py` 提取流元数据、代表帧、contact sheet、AAC 音轨与本地 ASR。签名参数只保留 host、路径和 SHA-256，不写入结果文件。

## 实测结果

- 测试短码：`DfajF1zvsbl`，公开 Reel。
- embed 匿名 HTTP 200，原始 HTML 与 SHA-256 已保留。
- 视频实际下载 4,244,858 字节，`video/mp4`，字节 SHA-256 `7e43fe52a374494fceae5a6e76927e5c55148bd4464b428c35aff06c1dfc08d0`。
- 流元数据：H.264 720x1280，20.06 秒；AAC 音轨。
- 生成 6 帧和 1 张 contact sheet，共 7 个视觉路径，全部由模型用 `view_image` 直接查看。
- 本地 ASR 前 45 秒结果为 `[Music]`，即未识别到语音；这不证明绝对没有语音。

## 请求头变体边界

同一 embed URL 在完整 Chrome UA 下返回 543,920 字节、**不含** `video_url` 的页面变体；在简单 `Mozilla/5.0` 下返回 249,662 字节、含视频直链的变体。适配器对 embed 请求用简单 UA，对 CDN 下载用完整 UA 加正常站点 Referer。两种原始响应都已保留回执。

## 边界

- 只下载 embed 暴露的一个公开视频变体，原始上传画质和非公开媒体不推断。
- 签名 CDN URL 有时效，结果只保存其 SHA-256。
- 评论和完整回复树不在此适配器范围，仍走有界的 embed / yt-dlp 评论路线。
- 帧与音轨是原始素材，语义判断由研究者完成；`complete=false`。

## 证据文件

- `assets/live-receipts-1.6.219/instagram-video-media-adapter-1219b/instagram-video-media-result.json`
- `assets/live-receipts-1.6.219/instagram-video-media-adapter-1219b/instagram-video-visual-observation-1219.json`
- `assets/live-receipts-1.6.219/instagram-video-media-adapter-1219/instagram-embed-captioned.html`（无视频字段的 UA 变体）
