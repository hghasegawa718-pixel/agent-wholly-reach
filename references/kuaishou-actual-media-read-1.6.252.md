# 快手公开视频实际读取（1.6.252）

从包内公开 `fetchVideoWork` 回执取 photoId `3x939pzdn2kawvw`，用 `research_kuaishou_video_media.py` 匿名下载 9,557,027 字节 mp4，抽出 4 帧、contact sheet、AAC 音轨与 15 秒 ASR 样本。固定出口 `http://127.0.0.1:7890`，无登录、Cookie、令牌、浏览器 profile、验证码绕过或身份轮换。四帧与 contact sheet 均用 `view_image` 逐张读取。

画面是一条“今日热点”短视频，标题“身价百亿却穿百元运动服跑马拉松，这对夫妻把豪门活成了普通人”。帧 01 是 809 号女性跑者在人群中，字幕“10公里一起跑完！霍启刚郭晶晶同框参赛”；帧 02 是两人穿蓝色运动服并肩行走，字幕“没有保镖开道，没有刻意摆拍……能一起流汗”；帧 03 是两人在室内挥手，字幕“十年夫妻，还能一起跑，这就够了”；帧 04 是 809 号跑者竖大拇指，字幕问“你觉得最好的婚姻状态是什么样？”。ASR 转录只有 9 字节，没有可用语音内容；结论来自直接读图。

只抽样 4 帧，`complete=false`；字幕是画面内嵌文字，不是平台提供的可下载字幕轨。

## 回执

- `assets/live-receipts-1.6.252/kuaishou-video-1652/kuaishou-video-media-result.json` SHA-256 `1216a15dee0ccaccf737af8901af315c0b7db595e9fab5b9bd7a14047f09634c`
- `assets/live-receipts-1.6.252/kuaishou-video-1652/photo-info.json` SHA-256 `1f13445bb5e68b6f816dcd88e2e7f55dbb0936253e96cc8b4b198741de00d24c`
- `assets/live-receipts-1.6.252/kuaishou-video-1652/media/media-full-read-result.json` SHA-256 `64d221a3ccbfa51537cd387a727a12f6ce6c7876acdd5c5253a5914dfe0253ee`
- `assets/live-receipts-1.6.252/kuaishou-video-1652/media/downloaded/direct-media.mp4` SHA-256 `5fd78a66a814382d7c31baa29306dac656842bcc107ef5a13242c677aa9d78cd`
- `assets/live-receipts-1.6.252/kuaishou-video-1652/media/contact-sheet.jpg` SHA-256 `cbbceef7002fae6a989be892af5f41e3448db898846608ee140305295a08b8a4`
- `assets/live-receipts-1.6.252/kuaishou-video-1652/media/frames/frame-01.jpg` SHA-256 `fd3e1a12d63f1a3b93f46fc289023e10c173222c19932b64ca128ad4d1f128b1`
- `assets/live-receipts-1.6.252/kuaishou-video-1652/media/frames/frame-04.jpg` SHA-256 `8abff752a50919834931e4581f359855555155cb7bcaaf2607679a57acdf3ea9`
- `assets/live-receipts-1.6.252/kuaishou-video-1652/media/transcript.txt` SHA-256 `5961e0ef0d7be2a5a0452c5b17c4dd78be43b8c8f45b64ef0982a7b45df34858`
- `assets/live-receipts-1.6.252/kuaishou-video-1652/visual-review-1652.md` SHA-256 `6426ca2166be86780a9586da4baf9f12103e1d18e2a15871d552bbc80d567b99`
