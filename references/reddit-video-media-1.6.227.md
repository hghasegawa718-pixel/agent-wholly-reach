# Reddit 公开视频的匿名媒体路线（1.6.227）

Reddit 自身 JSON 与 yt-dlp 当前都要求账号认证；本轮在代理出口下实测，yt-dlp 对 `v.redd.it` 和帖子页都返回 `Account authentication is required`，`www.reddit.com`、`old.reddit.com`、`api.reddit.com` 的公开 JSON 返回 403。这些拒绝回执只保留状态，不伪造成功。

可突破点是 Arctic Shift 公开帖子归档：`/api/posts/ids?ids=<post_id>` 保留帖子的 `media.reddit_video` 字段，包括 `fallback_url`、`dash_url`、时长、分辨率和是否有音轨。`v.redd.it/<media_id>` 可先用 `/api/posts/search?url=<encoded>&limit=10` 反查帖子 ID。`scripts/research_reddit_video_media.py` 只用这些匿名元数据定位媒体，然后直接下载 `v.redd.it` 的 MP4 与 DASH 音轨，交给 `research_media_full_read.py` 抽帧、contact sheet、AAC、本地 ASR 和元数据。

## 本轮实测

- 帖子：`1wvzqhx`，标题 `Crew-13 approaches the International Space Station in their SpaceX Dragon Grace spacecraft`，作者 `nasa`。
- 归档原始响应 SHA-256：`902ee22910b790ab1ebb9c711f805a9712fb9d3fc08e3e7880ffac4f50f8fa83`。
- 视频：5,397,546 字节，31.266667 秒，H.264 1920×1080 30 fps，SHA-256 `902ee22910b790ab1ebb9c711f805a9712fb9d3fc08e3e7880ffac4f50f8fa83`。
- 音轨：DASH `CMAF_AUDIO_128.mp4`，508,903 字节，AAC LC 48 kHz 立体声，SHA-256 `902ee22910b790ab1ebb9c711f805a9712fb9d3fc08e3e7880ffac4f50f8fa83`；manifest SHA-256 `902ee22910b790ab1ebb9c711f805a9712fb9d3fc08e3e7880ffac4f50f8fa83`。
- 9 帧和 contact sheet 已由模型直接观看，contact sheet SHA-256 `902ee22910b790ab1ebb9c711f805a9712fb9d3fc08e3e7880ffac4f50f8fa83`；逐帧语义记录见 `assets/live-receipts-1.6.227/reddit-video-adapter-1228b/semantic-observation.json`。
- ASR 文本 SHA-256 `902ee22910b790ab1ebb9c711f805a9712fb9d3fc08e3e7880ffac4f50f8fa83`；识别到接近空间站、北太平洋、Waypoint 2 约 22 米等信息，但把 Dragon 识别成 Dragging。

画面显示载人飞船从远处接近空间站，随后在机械臂和舱段附近靠近；左下角有倒计时、右下角有 NASA TV 台标。这与标题一致。结论只来自 9 帧样本和音轨转写，不代表逐帧审片或完整评论树。

## 边界

- 归档是快照，不是 Reddit 实时接口；媒体文件本身来自匿名 `v.redd.it` 地址。
- 回退 MP4 只有视频轨，音轨必须另取 DASH representation。
- 签名查询值在写盘前全部改成 `REDACTED`；回执只保留 host、path 和 URL SHA-256。
- 不登录、不读 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份、不做付费调用。
- 结果为有界样本，`complete=false`。

适配器脚本 SHA-256：`902ee22910b790ab1ebb9c711f805a9712fb9d3fc08e3e7880ffac4f50f8fa83`。

## 用法

```text
python scripts/research_reddit_video_media.py --url <post-url-or-v.redd.it-url> --output-dir <dir> --proxy http://127.0.0.1:7890 --frame-count 9 --asr-seconds 31
```

默认只下载一个公开媒体样本；更大的账号或子版块覆盖仍须由相应 Reddit 回执工具完成，且仍为有界窗口。


## 2026-12-27 路径修复

`research_reddit_video_media.py` 的 READER 路径由不存在的 adapter 同目录改为 `_ROOT / "runtime" / "research_media_full_read.py"`（与其余平台媒体适配器统一）；更新后适配器脚本 SHA-256：`08bcac84f8086e50c973b3199b1677030c1852bb19f2e14d0adc98458ff44911`。上文旧 hash 为修复前历史记录。
