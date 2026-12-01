# B站公开视频实际读取（1.6.250）

yt-dlp 直连 B站搜索端点返回 HTTP 412，所以先用技能内的 WBI 签名公开搜索取到 BV `BV1L6Hc6nEQK`，再用 yt-dlp 按视频 URL 匿名下载。固定出口 `http://127.0.0.1:7890`，无登录、Cookie、令牌、浏览器 profile、验证码绕过或身份轮换。视频为 480x360 HEVC + AAC，209.032 秒，5,650,406 字节。

四帧与 contact sheet 均经 `view_image` 实际读取：帧 01 是无字幕版 NASA Artemis 发布台；帧 02 是英文版同一画面，字幕 “I just wanted to get a gut check on how we’re feeling about the upcoming proximity ops demo.”；帧 03 是白衬衫男性发言者特写，字幕 “Was this similar?”；帧 04 是中英对照版，字幕标出 “Bert Dicht from Ad Astra Magazine, National Space Society”。元数据描述说明这是 Artemis II 记者会原声精听，Bloomberg 记者提问 proximity operations demo，全片三遍递进。

B站未提供可下载字幕；15 秒 ASR 转录 262 字节，含 Lauren Grush 提问和官员回答，只作音轨样本。只抽样 4 帧，`complete=false`。

## 回执

- `assets/live-receipts-1.6.250/bili-wbi-search/bilibili-wbi-search-result.json` SHA-256 `aae608aafb40a8dda50faf738aa95dddb88b88fc1359282dc317188bd8844fcc`
- `assets/live-receipts-1.6.250/bili-video/ytdlp-result.json` SHA-256 `e66bb55d1abdc5fdd6ecb12bea9b47513adb1c2ad5117e1005841d4bcca816f8`
- `assets/live-receipts-1.6.250/bili-read/media-full-read-result.json` SHA-256 `88d2e1e3e5be04ddd8aa0f36da84d5e08d3cab0311589e7b6ea7ff5e328f94f9`
- `assets/live-receipts-1.6.250/bili-video/BV1L6Hc6nEQK.mp4` SHA-256 `667ace590b52e5af1201b1ef45baa6aa7c8c6440aebd153f0712ebae9c96e0e4`
- `assets/live-receipts-1.6.250/bili-read/contact-sheet.jpg` SHA-256 `c3d33f951760d8bf525b202ed5a74004df2294ba37371fd372fefe36ea80c5b1`
- `assets/live-receipts-1.6.250/bili-read/frames/frame-01.jpg` SHA-256 `3b5698335c5ed62231ce74a988c26638577c74b8a556deb78e1f076747723f0b`
- `assets/live-receipts-1.6.250/bili-read/frames/frame-04.jpg` SHA-256 `b14daa18af1289918dac77126a7617903aaf68ff72b8d106c6a63de5c65ab7eb`
- `assets/live-receipts-1.6.250/bili-read/transcript.txt` SHA-256 `45e31a7bad34ec985385b91b673726780675eecd1bae71a7c364f4de449ed814`
- `assets/live-receipts-1.6.250/bili-read/visual-review-1650.md` SHA-256 `299ff4d28a3956f1d804863f9bb0b7f031a3dc0717f48903f04f7ea34d79a1ab`
