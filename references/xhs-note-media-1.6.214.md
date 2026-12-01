# 1.6.214 小红书公开笔记媒体完整读取

用户要求视频网站必须实际下载视频并读取画面、音轨和字幕；其他社交平台检索到视频或图片也要取回信息。此前小红书只有正文、评论样本适配器，公开页 inline state 中的 CDN 媒体地址被丢弃。本轮补上 `scripts/research_xhs_note_media.py`。

## 路线

用一次性 cloak 浏览器（不读 profile、不登录、不读 Cookie）打开带公开 `xsec_token` 的笔记 URL，读取页面自身的 `window.__INITIAL_STATE__.note.noteDetailMap`，从中取得公开 CDN 的视频 `masterUrl`、字幕和图片地址。签名 URL 不写盘，只保留 host 与 URL SHA-256。媒体字节实际下载后交给 `research_media_full_read.py`：视频产出 6 帧、拼图、AAC 音轨与本地 ASR，图片产出可查看副本；所有 visual_review 路径由模型逐张 `view_image` 复核，OCR 与 ASR 只作辅助。

## 线上回执

- 笔记：`6aa0baa4000000002502d87e`（公开分享链接，token 未写入回执）
- 适配器 SHA-256 `7e4191ce5a6d43e498625dda457aa8fab20eb3cfeb30bc7050ad8198d3ed8d6f`
- 结果 `assets/live-receipts-1.6.214/xhs-note-media-adapter-1214/xhs-note-media-result.json`，SHA-256 `8694f7c53dd0dd32854abb4f42f93acd3c7480921a38fd5c3efcc04c2af1bf30`
- 视频 49,644,647 字节，SHA-256 `ebaaf9c4f9d0f759d15ed3500dd86328b8d093376088eeed27447e644a8a430c`；H.264 720×960；6 帧 + 拼图；AAC SHA-256 `b961283188e8cd85b02a0f064bc99760b4d0cd5fd70ad1a7186937df7fefafa9`
- 字幕 3 条，其中 en-US 1,043 字节 `a053a50eec9dac9a92eca80bb659252fed035b6b80e8d06812c867579a8f24df`，source 782 字节 `6db72c5ef7c6dd9602a2b0f98c42f3bfdc882504f5600a3fa6651f7361f74ff7`
- 封面图片 70,176 字节，SHA-256 `882e02a90089289fcc30b8de34675144323c79efebaa4843b48a7a658a5b77f5`
- 直接视觉复核 `assets/live-receipts-1.6.214/xhs-visual-observation-1214.json`，SHA-256 `52df6bf6011643da2beb0bad757a24ae9fe79b4a26fc633dffa654d98690bef6`，8 个 visual_review 路径全部查看：草地水沟、儿童泳池、古街婴儿车、草地追马、雾中桥上、厨房地上等搞笑片段，封面为男子抱着贴贴纸的婴儿。本地 ASR 只得到 “Hey, come on. Hey.”，未作为内容证据。

## 边界

这只是该公开笔记当时 state 暴露的媒体窗口；评论仍需登录，媒体和字幕是单次样本，`complete=false`。不读 Cookie、令牌、浏览器 profile，不绕验证码，不轮换身份；签名 URL 过期后应重新取得公开链接并另存回执。
