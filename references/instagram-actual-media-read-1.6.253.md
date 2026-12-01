# Instagram 公开视频实际读取（1.6.253）

公开帖子 `https://www.instagram.com/p/DfajF1zvsbl/` 的 embed 页给出公开 CDN 媒体；`research_instagram_video_media.py` 匿名下载 4,244,858 字节 mp4，抽出 4 帧、contact sheet、AAC 音轨与 15 秒 ASR 样本。固定出口 `http://127.0.0.1:7890`，无登录、Cookie、令牌、浏览器 profile、验证码绕过或身份轮换。签名媒体 URL 值没有保存。

四帧与 contact sheet 均经 `view_image` 读取：米白色小瓷砖墙的室内走廊/地下通道中，一名戴深色帽子、穿黑色羽绒外套和浅灰运动裤的人从右侧走过，随后正面微笑并与镜头持有者握手/碰手，最后镜头转回空走廊。画面没有可读字幕；ASR 转录只有 9 字节，因此不推断人物身份、对话或地点。只抽样 4 帧，`complete=false`。

## 回执

- `assets/live-receipts-1.6.253/instagram-video-1653/instagram-video-media-result.json` SHA-256 `a84b81f5c12fd2a7c4f97920e9b960095afb5319d8cc3b13e05dd3150fd20bf3`
- `assets/live-receipts-1.6.253/instagram-video-1653/retained-video.mp4` SHA-256 `7e43fe52a374494fceae5a6e76927e5c55148bd4464b428c35aff06c1dfc08d0`
- `assets/live-receipts-1.6.253/instagram-video-1653/video-read/media-full-read-result.json` SHA-256 `0a282c8b112f0c4e710dc8f4768faa3094f1b53af756cd73b492cb5e94c3a5a6`
- `assets/live-receipts-1.6.253/instagram-video-1653/video-read/contact-sheet.jpg` SHA-256 `7705a596dc9f6219a4eb494b3294011324e6dce73f159f29c3f0025f3adf6f08`
- `assets/live-receipts-1.6.253/instagram-video-1653/video-read/frames/frame-02.jpg` SHA-256 `09cad0b85f493685979db053ccf17e3085bf0e859f1053da914505e3eb2fd46b`
- `assets/live-receipts-1.6.253/instagram-video-1653/video-read/frames/frame-03.jpg` SHA-256 `a936af694549afbb7d5bc5636d8d0586830ef733838379921035ccc4d5be2fe1`
- `assets/live-receipts-1.6.253/instagram-video-1653/video-read/transcript.txt` SHA-256 `5961e0ef0d7be2a5a0452c5b17c4dd78be43b8c8f45b64ef0982a7b45df34858`
- `assets/live-receipts-1.6.253/instagram-video-1653/visual-review-1653.md` SHA-256 `356826e59ed8db0a37803f647c08a33aef213a1d1fd770922771c7414ced857c`
