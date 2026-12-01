# Kuaishou public video full read (1.6.210)

Kuaishou H5 metadata already yielded `mainMvUrls` through an anonymous POST, but the earlier pipeline retained only metadata and old signed URLs later expired with HTTP 403. This release adds `scripts/research_kuaishou_video_media.py`: it accepts either a fresh anonymous H5 receipt or a photo id, selects the first public media URL, calls the mandatory media reader with the fixed proxy, and records only the selected host and URL SHA-256. No cookie, token, browser profile, login state, CAPTCHA bypass or identity rotation is used.

Adapter SHA-256 `e4a286529ff2120839f7d8e4a2e7e0f23c1f0e11372f8861f8368e315fa42b7c`.

## Actual anonymous run

- Fresh H5 receipt: `assets/live-receipts-1.6.210/kuaishou-h5-fresh-1210/kuaishou-photo-result.json`, SHA-256 `589b567bd497696f1c0c4cc230f0b2907f110ec08c29c4050494e1d2c7c9d0e8`.
- Adapter receipt: `assets/live-receipts-1.6.210/kuaishou-video-adapter-1210/kuaishou-video-media-result.json`, SHA-256 `1211a369adc46c7b56e9eeb20023de6f8a7c3088a1384f6058e622c3a9e9b947`.
- Media: 9,557,027 bytes, SHA-256 `5fd78a66a814382d7c31baa29306dac656842bcc107ef5a13242c677aa9d78cd`; H.264 720x1280 plus AAC, duration 35.566 s per H5 metadata.
- Extraction: 6 frames, 6 frame OCR rows, 7 model-ready visual_review images (contact sheet plus frames), AAC 579,217 bytes SHA-256 `11315c615cf6406db88e54d3964836898ca147bce0f3d5fdfd0df0053e2db470`, local ASR transcript SHA-256 `6e37b1c879605a5598d9846138400756532aed22ac23c3200a141bfd6a6a8300`.

I directly viewed the contact sheet with `view_image`. It shows a public marathon short video with runners in blue event shirts and bibs on a city course, an on-course interview and a man and woman together at the event; blue caption cards overlay the sampled frames. The visual observation is retained in `assets/live-receipts-1.6.210/kuaishou-visual-observation-1210.json`, SHA-256 `63a7fc208c05ceafaf6bce0f23052fdb162fe986fabc6b1c95e7a744bd7ad009`.

`complete=false`. Frames and ASR are bounded samples; the signed media URL may expire and only its host and digest are stored. Comments remain a separate bounded route.
