# B站视频本地重读与媒体路径修复（1.6.307）

`research_media_full_read.py` 的 `--local-file` 原来只在 URL 路径看起来像直接媒体时生效；传 B站 页面 URL 加本地已下载 MP4 时仍会走 yt-dlp 下载，导致失败。本版先检查本地文件是否存在，存在就直接用其字节重读，不触发网络下载；`acquisition=retained_local_bytes` 写入回执。

实测用已保留的 `BV1FDWv6bEGe` 视频原件（50,434,625 字节）重读：ffprobe 读出 AV1 640×360、30 fps、AAC 音轨；抽 8 帧、1 张 contact sheet、导出音轨并生成 30 秒本地 ASR。模型实际 `view_image` 读取 contact sheet：画面是魔兽世界风格户外地图与石质副本通道，中文内嵌字幕包括“你们说这个副本里面”“我们跟着他去打小怪”“我们不断复活不断打”“我去我变羊了”，片尾是蓝色魔兽世界标版与“我和朋友们也是已经开始爽玩了”。ASR 仍把中文误转成英文，只保留为音轨存在回执，不作为正文证据。回执 `assets/live-receipts-1.6.307/bilibili-video-reread2/media-full-read-result.json`。

两个当前可见动态 `415253806` 和 `236871317` 经 `research_bilibili_dynamic_media.py` 实测都是 `MAJOR_TYPE_NONE`，没有图片或视频，0 不是适配器失败而是目标没有媒体。回执分别在 `assets/live-receipts-1.6.307/bilibili-dynamic-media-*/`。

结果仍标 `complete=false`：帧和音轨是有界样本，画面语义需研究者复核。全程不登录、不读 Cookie 值/令牌/browser profile，不绕验证码、不轮换身份、不调用付费服务。
