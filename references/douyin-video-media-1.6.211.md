# Douyin public video full read (1.6.211)

`research_video_ytdlp.py --mode video` on a public Douyin URL currently returns `login_or_access_required` because yt-dlp asks for fresh cookies. That is retained as a boundary receipt. The new `scripts/research_douyin_video_media.py` instead uses the existing ephemeral anonymous browser adapter to capture the page's own signed MP4 source, downloads it under a hard byte cap, then calls the mandatory media reader for frames, audio, local ASR, frame OCR and model-ready visual_review paths. No login, cookie, token, browser profile, CAPTCHA bypass or identity rotation is used. Signed URLs are never stored; only host and SHA-256 are retained.

Adapter SHA-256 `9f140d7fa4861df8f61d9ab56bb297311915a42310c5cd70b226d806f0617966`.

## Actual run

- Video: `https://www.douyin.com/video/7461071941089103155`; result receipt `assets/live-receipts-1.6.211/douyin-video-media-adapter-1211/douyin-video-media-result.json`, SHA-256 `7446c70a4e7ac1e75062741ed938dccc85f21d703f1c6319538031567b3107a9`.
- Media: 756,459 bytes, SHA-256 `7a02b07d3224df41bda8c89393dedb52db43c485ed3ced221f93705f29a4debe`, HTTP 200 from a public Douyin CDN host.
- Extraction: 6 frames, 6 frame OCR rows, 7 visual_review paths, AAC 372,536 bytes SHA-256 `fd486ccf0911737249f35c5fda3f78e7878750d3717a1642d5595cf90378259f`, local ASR transcript SHA-256 `5fcf8a05e7c19ed80f755cd4d7d2a5598dad25bc89609b0543a9b212d5b5dd4c`.
- I directly viewed the contact sheet. It shows a public instructional screen recording with a title card, a coastline image, and green-background app navigation steps marked by red arrows and large yellow labels. Visual observation receipt: `assets/live-receipts-1.6.211/douyin-visual-observation-1211.json`, SHA-256 `14b50d07057ccb2212c435d3a6ee0bfe9a89a518d69222d4f980b912c404ea61`.
- Comments showed a login overlay; no comment bodies were fabricated. `complete=false`.
