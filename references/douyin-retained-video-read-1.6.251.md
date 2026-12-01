# 抖音保留字节画面审读（1.6.251）

1.6.211 已保留抖音公开视频 `https://www.douyin.com/video/7461071941089103155` 的 756,459 字节 mp4（SHA-256 `7a02b07d3224df41bda8c89393dedb52db43c485ed3ced221f93705f29a4debe`）。本轮不读登录态；直接对页面 URL 重跑媒体读取会因新鲜签名/Cookie 失败，因此用保留字节的 `file://` 本地路径重新解码，抽出 4 帧、contact sheet、AAC 音轨与 15 秒 ASR 样本，并用 `view_image` 逐张读图。

画面内容：帧 01 是手绘标题“找不到抖音下单购买的商品订单？”，小字“别急，只需四步就能搞定！”；帧 02 是海浪背景与抖音图标，红箭头指向图标；帧 03 是个人页菜单，“我的订单/充值中心/券红包/小时达/购物消息”等入口，箭头指向“我的订单”，画面字幕有误写成“商域”；帧 04 是绿色“订单显示区域”及一条“运输中 预计明天送达”的订单记录。15 秒 ASR 转录 264 字节，与画面中文教程不完全一致，只作音轨样本，步骤结论来自直接读图。

只抽样 4 帧，`complete=false`；没有重新读取 Cookie、令牌、登录态或浏览器 profile。

## 回执

- `assets/live-receipts-1.6.251/douyin-source-1211/douyin-video-result.json` SHA-256 `1f15310c8e43c590422a66ce0aa6329fcf2938d30b5b70bf6c040ef27ab8108d`
- `assets/live-receipts-1.6.251/douyin-retained-read-1651/media-full-read-result.json` SHA-256 `f95d60a3ea3ac9e5c5535610f14d2693cbb9bbe71f9ba02e40a674db20e8c1d6`
- `assets/live-receipts-1.6.251/douyin-retained-read-1651/downloaded/direct-media.mp4` SHA-256 `7a02b07d3224df41bda8c89393dedb52db43c485ed3ced221f93705f29a4debe`
- `assets/live-receipts-1.6.251/douyin-retained-read-1651/contact-sheet.jpg` SHA-256 `599b2ad109dcd8981b4dede96a4caae42321f0557daf20b7d566773d86612a1b`
- `assets/live-receipts-1.6.251/douyin-retained-read-1651/frames/frame-01.jpg` SHA-256 `0f4228a5ae3174b22d74af1104006e3f9245eb114907848a43aa082a3856dd02`
- `assets/live-receipts-1.6.251/douyin-retained-read-1651/frames/frame-04.jpg` SHA-256 `1c7a1cf93f857f5af2f79088c7428f37550cf6ce8a14a0075349ba087165afdc`
- `assets/live-receipts-1.6.251/douyin-retained-read-1651/transcript.txt` SHA-256 `39714a32bae2e33b58eea6f939562264336685e8a6a7173fa50ea9c96603d856`
- `assets/live-receipts-1.6.251/douyin-retained-read-1651/visual-review-1651.md` SHA-256 `4a4eef88d039ba8f5d3902b12516c7f3ebfb1ec6d07fd5a420e6857e75a6c151`
