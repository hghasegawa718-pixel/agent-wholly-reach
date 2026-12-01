# TikTok 签名源的媒体强制读取（1.6.236）

1.6.235 的匿名签名路线只读评论；本轮把同一套随包 MIT 签名器接到视频本体。适配器从公开 `/api/item/detail/` 选择有符号 play link 的最小合适清晰度，实际下载 MP4，再调用 `research_media_full_read.py` 读取 ffprobe 流信息、6 张代表帧、contact sheet、AAC 音轨、本地 ASR 与站内字幕。签名 URL 和站点会话值只留在内存，回执不含这些值。

## 线上实测

- 视频 `7304809083817774382`，选中 540p H.264，576×1024，3,880,722 字节；视频文件 SHA-256 `3a42053d0da15be6ca11d745af5368a2c87c723baa9242cd8a36d04e35e5835a`。
- 元数据：`signed-metadata.json`，SHA-256 `929ac609a702a46a23f63e4c4c8bea06d92fd674b22956c8bee8d3d5704ec0f1`；无签名 URL。
- 站内字幕：eng-US 自动字幕 37 段，`signed-captions.json` SHA-256 `968b887e76fb9c3e0415013a2e58b9c7642de202c6b4722f8b7e1d522b56b8cd`。
- 媒体全读：`media-read/media-full-read-result.json` SHA-256 `19f3adcb15385dfe8f339b61016872dc66c27de9cef2ab7a44a0420f5fed5990`；6 帧、contact sheet、AAC 音轨、本地 ASR 均生成，OCR 只作旁证。
- 总结果：`assets/live-receipts-1.6.236/tiktok-signed-media-16236-v2/result.json` SHA-256 `b62754b0e06b2dd041a4a6c4c2a6c1d848b0f968907f3f55f28f716189008b96`。
- 模型已直接查看 contact sheet 与 6 张帧；`semantic-review.json` SHA-256 `b4deb2d3fbe9ed8fa308c0f3571a9f9e2da0f5612b4d337817ca326c58c8784c` 记录观察：金发戴眼镜的人用橙色、青色、绿色和白色钩织环串成彩色手链，举起展示，最后挂在室内藤编吊篮附近。画面、站内字幕和 ASR 相互印证。

## 边界

`--url` 传的是本地文件描述符 `.../direct-media.mp4`，媒体字节来自此前保留的下载文件，不代表再次联网抓取该描述 URL。只下载了一个公开清晰度，未逐一下载其他 rendition；6 帧是抽样，不是逐帧审片。结果保持 `complete=false`，评论树覆盖另见 1.6.235 的 `complete=false` 回执。
