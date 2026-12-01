# X 公开视频实际读取（1.6.248）

对已读公开帖 `https://x.com/Tesla/status/2124222447855743019` 的公开媒体做实际下载与画面审读。FxTwitter 公共 JSON 给出 1280x720、46.506 秒的 mp4；适配器下载 6,327,642 字节，抽出 4 帧、contact sheet、AAC 音轨与 ASR 文本。四帧与 contact sheet 均经 `view_image` 实际读取，观察记录随回执保存。

画面记录：帧 01 是白天道路跟车画面，字幕 “Self-Driving Engaged” 与 “9x safer than a human”；帧 02 是夜间城市车机大屏，显示 10:09 PM 到达、38 mi、4 分钟和速度 72；帧 03 显示 12:37 arrival 与速度 70；帧 04 是驾驶员手扶方向盘，中控屏显示高速公路可视化与 25° 环境温度。ASR 转录只有 16 字节，没有可引用的语音内容，因此不从音轨推断论据。帖子正文的 FSD v15、安全提升、Reality View、测速摄像头和 Bike Rack Mode 属于原文主张，与画面证据分开。

固定出口 `http://127.0.0.1:7890`，无登录、Cookie、令牌、浏览器 profile、验证码绕过或身份轮换。只抽样 4 帧，`complete=false`；OCR 文本只作补充。

## 回执

- `assets/live-receipts-1.6.248/x-video-tesla-1648/x-video-media-result.json` SHA-256 `ba9ea09a784d9b06ddf59afcd4fb091b9450cc3b789ead0f9242f15b566f8b9d`
- `assets/live-receipts-1.6.248/x-video-tesla-1648/fxtwitter-status.json` SHA-256 `29a5321760236f15fb0ed878dca3497217f46cfef006222b3e2556afa9c36259`
- `assets/live-receipts-1.6.248/x-video-tesla-1648/video-read/media-full-read-result.json` SHA-256 `665e1ebf42f5e1d8e4556110ea0b77be899171c7c450c001124407f578f8d8bc`
- `assets/live-receipts-1.6.248/x-video-tesla-1648/video-read/downloaded/direct-media.mp4` SHA-256 `79dba33ae6256b44cdc4542c85debf52c6d4a185ddafd1ee95e4ab363bef50ff`
- `assets/live-receipts-1.6.248/x-video-tesla-1648/video-read/contact-sheet.jpg` SHA-256 `c30dc9b50fde540cc1f978127532d589afe4e988aef40d221f8c19fcc2b252c7`
- `assets/live-receipts-1.6.248/x-video-tesla-1648/video-read/frames/frame-01.jpg` SHA-256 `4e95795487884c9f3b9baa426027ebb15e14de6e5f9e417631b0560188917e65`
- `assets/live-receipts-1.6.248/x-video-tesla-1648/visual-review-1648.md` SHA-256 `cb7a8397b895a08b2f8a3d123800394cdd6b191a7abdcdfa545f40c6c1ab2c8e`
