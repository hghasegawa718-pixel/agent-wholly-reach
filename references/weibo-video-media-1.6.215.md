# 微博公开视频完整媒体读取（1.6.215）

此前匿名 `requests` 直接请求 `weibo.com/ajax/statuses/show` 只得到 Sina Visitor System 外壳。1.6.215 改用一次性 Cloak 浏览器打开公开视频页，让站点自行完成普通匿名访客流程；浏览器页面上下文再读取同源公开 JSON `/ajax/statuses/show?id=<status_id>`。不读取 Cookie、令牌或浏览器 profile，不输入验证码，不轮换身份。

接口确认返回 `ok=1`，`page_info.media_info.playback_list` 给出 `mp4_1080p`、`mp4_720p`、`mp4_hd` 的公开直链、码率、分辨率、时长和编解码字段。适配器按 `--max-video-mb` 选择预算内最高画质，实际下载文件并交给 `research_media_full_read.py` 提取帧、拼图、AAC 音轨、本地 ASR、元数据和 `visual_review` 图片路径。模型必须直接用 `view_image` 查看全部 `visual_review` 图片，再据画面下结论。

结果 JSON 不保存签名 URL，只记录 host 与 URL SHA-256；原始公开 JSON 和浏览器桥回执单独保存，以便复核。本适配器只读一个公开视频样本，不读评论树，结果固定 `complete=false`。

## 本次实测回执

- 适配器：`scripts/research_weibo_video_media.py`，SHA-256 `a3867cb00c8c4d231c565a4e6067c2147ae486c649e58a839c3fdccb0f9ab595`
- 视频 ID：`5352434046339577`
- 结果：`assets/live-receipts-1.6.215/weibo-video-media-adapter-1215/weibo-video-media-result.json`，SHA-256 `1f67ad2c4070c5630e4f7884632146fc2d336ec9ea2a0034ee7817edff5d49b1`
- 原始公开 JSON：`assets/live-receipts-1.6.215/weibo-video-media-adapter-1215/weibo-status-show.json`，SHA-256 `9f8780ed43b84f97919a611c56b34eec4f7412a74ed8e23985ff77841caa812c`
- 浏览器桥回执：`assets/live-receipts-1.6.215/weibo-video-media-adapter-1215/browser-bridge-stdout.json`，SHA-256 `fc0db82f4663849b0f79bb930fcf5c3269671816b82b627cf4561f4d2b2d12c7`
- 视觉观察：`assets/live-receipts-1.6.215/weibo-video-media-adapter-1215/weibo-visual-observation-1215.json`，SHA-256 `f1a8a1d94cba157528788a5fb4250866d0fd1a2607e7a7a1863583923726f392`
- 视频：1080p，1920×1080，82,036,559 字节，SHA-256 `60d7d49de2c27830d9129dd8fd69375112c90685d1c6e6c2b4d18ea3e7b9ccd2`
- 媒体读取：6 帧 + contact sheet，AAC 音轨，本地 ASR 文本；7 个视觉复核路径均已直接查看

## 画面观察摘要

抽样帧显示“人民日报新媒体”水印，红军/解放军题材的渡河、木板架设、士兵特写、夕阳塔楼与竖排字幕。字幕片段可辨“信仰在心头”“铭刻祖国河山”等。更多细节以回执中的帧图和拼图为准；这只是一段视频的抽样画面，不代表完整视频内容或视频集合。

## 边界

- 仍不读取登录态内容和评论树。
- 浏览器自动产生的匿名访客状态不是用户凭据，脚本不导出或保存它。
- 原始 JSON 中有签名 CDN 地址，不要复制到交付件或聊天；结果 JSON 已经做了脱敏。
- 如果公开接口改为 `ok != 1` 或返回验证页，适配器按失败记录，不重试、不解验证码。
