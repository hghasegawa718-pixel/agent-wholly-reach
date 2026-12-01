# TikTok 公开视频实际读取（1.6.255）

公开视频 ID `7304809083817774382` 用 `research_tiktok_signed_media.py` 在固定出口 `http://127.0.0.1:7890`、国家参数 SG 下匿名取得 540p h264 视频（576x1024，3,880,722 字节），并抽出 4 帧、contact sheet、AAC 音轨、15 秒 ASR 样本与 eng-US 自动字幕（37 段）。无登录、Cookie、令牌、浏览器 profile、验证码绕过或身份轮换；签名 URL 值不保存。

四帧与 contact sheet 均经 `view_image` 读取：前三帧是一名戴眼镜、穿白色 “WHITE FOX ARCHIVE” T 恤的人把橙、蓝、绿、白色钩织件沿白线排列固定；第四帧是成品挂在墙上，形似绿蓝身体、橙色脚与眼睛的小蜥蜴。平台自动字幕补充作者说曾想做 Taylor Swift 友谊手链，最后做家居装饰，加入绿色金属线防下垂，自称 1995 年出生并称成品为 “beautiful little lizard”。字幕由平台自动生成，可能有识别偏差；ASR 15 秒样本只作音轨补充。只抽样 4 帧，`complete=false`。

## 回执

- `assets/live-receipts-1.6.255/tiktok-video-1655/result.json` SHA-256 `7482e21056658dcd1f758b2aa56bf6f2be0e4b34920f078696673559aeb0c1f3`
- `assets/live-receipts-1.6.255/tiktok-video-1655/signed-captions.json` SHA-256 `968b887e76fb9c3e0415013a2e58b9c7642de202c6b4722f8b7e1d522b56b8cd`
- `assets/live-receipts-1.6.255/tiktok-video-1655/signed-metadata.json` SHA-256 `929ac609a702a46a23f63e4c4c8bea06d92fd674b22956c8bee8d3d5704ec0f1`
- `assets/live-receipts-1.6.255/tiktok-video-1655/downloaded/signed-video.mp4` SHA-256 `3a42053d0da15be6ca11d745af5368a2c87c723baa9242cd8a36d04e35e5835a`
- `assets/live-receipts-1.6.255/tiktok-video-1655/media-read/media-full-read-result.json` SHA-256 `7455bc421be672626cff07068301cfbc4147ae314625cf7d8214cadfb57ddd22`
- `assets/live-receipts-1.6.255/tiktok-video-1655/media-read/contact-sheet.jpg` SHA-256 `0d150534d5f698db279fba89a96a51d34038c70760be51ce93b6af67264246d9`
- `assets/live-receipts-1.6.255/tiktok-video-1655/media-read/frames/frame-01.jpg` SHA-256 `aedfb9d3092cd592c535f6f1f326e4577d05a932d529b82be1a68d07620e39ae`
- `assets/live-receipts-1.6.255/tiktok-video-1655/media-read/frames/frame-04.jpg` SHA-256 `2a456335102e0f31de2ca6c99166b612c64e4cd1ef06fd0f850556149e5a9707`
- `assets/live-receipts-1.6.255/tiktok-video-1655/media-read/transcript.txt` SHA-256 `3af86c2a4ead4f1ab3c00bed062627746d2164469a4c0e1de400ca653ce54fff`
- `assets/live-receipts-1.6.255/tiktok-video-1655/visual-review-1655.md` SHA-256 `354c0db29e1d14b9fffe47a1bf2d221133fa34799c9596dba110a8ab1422b3d6`
