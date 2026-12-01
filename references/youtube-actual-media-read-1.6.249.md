# YouTube 公开视频实际读取（1.6.249）

用 yt-dlp 公共搜索找到 NASA 官方视频 `Ke6XX8FHOHM`，再匿名下载并完整读取媒体。固定出口 `http://127.0.0.1:7890`，无登录、Cookie、令牌、浏览器 profile、验证码绕过或身份轮换。下载为 256x144 webm，13,896,665 字节；抽出 4 帧、contact sheet、AAC 音轨与 3 份 VTT 字幕。

四帧与 contact sheet 均经 `view_image` 实际读取：帧 01 是日落发射台上的 SLS 火箭与塔架；帧 02 是 Orion 在地球上空；帧 03 是飞行器靠近半亮月面；帧 04 是三顶红白降落伞张开。官方英文字幕给出 Artemis II 为 50 多年来首次载人登月任务、四名宇航员绕月、10 天试飞、Orion 深空生存验证、39B 发射台、322 英尺 SLS 与从 VAB 出发的 4 英里履带运输。10 秒 ASR 转录只有 119 字节，仅重复开头两句，所以以官方字幕为主要文本证据。

只抽样 4 帧，`complete=false`；画面结论来自直接读图，OCR 文本几乎没有可用内容。

## 回执

- `assets/live-receipts-1.6.249/youtube-artemis-video/ytdlp-result.json` SHA-256 `7b625e2bba4d22886d86f22809bd824a54aca1c6d00815d81fe8d102bd5d486d`
- `assets/live-receipts-1.6.249/youtube-artemis-read/media-full-read-result.json` SHA-256 `e2f1bd5f09792fae377e6bec84b3246a66291f5df6f6692e0ebeb3d476c3e87b`
- `assets/live-receipts-1.6.249/youtube-artemis-read/downloaded/Ke6XX8FHOHM.webm` SHA-256 `ba556e64418174b6e0d2f419fa63c7709f7c1baa6815c39fc27510710584514b`
- `assets/live-receipts-1.6.249/youtube-artemis-read/downloaded/Ke6XX8FHOHM.en.vtt` SHA-256 `e6d09017d5aed2eed7a4940b0569ed80f20cbff79ed0918a7e27c647e1888a88`
- `assets/live-receipts-1.6.249/youtube-artemis-read/contact-sheet.jpg` SHA-256 `992255be5408e311df500f70638695763d3fdf3a16d35cbcbdcf82adf5e28746`
- `assets/live-receipts-1.6.249/youtube-artemis-read/frames/frame-01.jpg` SHA-256 `8e29f23847dac985020ae5c756eba30ed650a0e8d8426dd539e2e7680b24581d`
- `assets/live-receipts-1.6.249/youtube-artemis-read/frames/frame-04.jpg` SHA-256 `86c036fef529eab7581fac6016d4121b7d1d1ee9713df543dd8fa1c51d873df7`
- `assets/live-receipts-1.6.249/youtube-artemis-read/visual-review-1649.md` SHA-256 `11fea4d2153c2fd26ea3e7a15a1d52f66d521a48b76f3ec5c26fd63b171a39a4`
