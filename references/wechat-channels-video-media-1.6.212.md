# WeChat Channels public video full read (1.6.212)

The first-party `channels.weixin.qq.com/finder-preview/api/feed/get_feed_info` endpoint returns description, author, counters, cover and scene metadata for a public `weixin.qq.com/sph/<id>` link, but no media source and no comment list. An anonymous public parser endpoint (`api.bugpk.com/api/wxsph`) resolves the same public link to a first-party `finder.video.qq.com` MP4. The new `scripts/research_wechat_channels_video_media.py` downloads that MP4 under a hard size cap and calls the mandatory media reader for stream probe, six frames, contact sheet, AAC audio, local ASR, frame OCR and model-ready visual_review paths. Only the signed URL's host and SHA-256 are retained; comments remain unavailable anonymously. No login, cookie, token, browser profile, CAPTCHA bypass or identity rotation is used.

Adapter SHA-256 `ea102edaf4aab4b492a085ccdebe25d83e4e255164ad810b6142acdf5ce5d739`.

## Actual run

- Public video `https://weixin.qq.com/sph/AYtCGrpUgl`; parser raw receipt `assets/live-receipts-1.6.212/bugpk-wx-1212/bugpk-raw.bin`, SHA-256 `68d12765e755ae28c6fbfc0bafc3222364c0e77c2b54b219fe62985e57284ad1`.
- Adapter result `assets/live-receipts-1.6.212/wechat-channels-video-media-adapter-1212/wechat-channels-video-media-result.json`, SHA-256 `2addb2dd65e36ec8e1237351b13928b9174ce6c86c317f8a44a5bf69547697c4`.
- Media: 6,316,416 bytes, SHA-256 `4263dc72a13a3e3a6abfdf7809ba254177598035bf504c2af564de48cb632a99`, host `finder.video.qq.com`, direct download.
- Streams h264 + AAC. 6 frames, 6 frame OCR rows, 7 visual_review paths. AAC 683,426 bytes SHA-256 `fdc220a01d180542d131eafdd3ec6476411b0da74fe95a8aa995b6c1e50f8750`; local ASR transcript SHA-256 `421c1123ff9f24b7d933d0eeee980082f54d410af8ec0f87659c0acd7e6d21ac`.
- I directly viewed the contact sheet: an outdoor community sports meeting on a red-and-green basketball court, participants in red-and-white shirts holding signboards, bicycle obstacle and sack relay events, a group photo beside a cable-stayed bridge, and court games. Visual observation receipt `assets/live-receipts-1.6.212/wechat-channels-visual-observation-1212.json`, SHA-256 `dd0fc3852763dc270395d2fcb16303e6c6273c3e674863c7aaf08b94902978bc`.
- The small local ASR model produced text unrelated to the frames; the receipt records it as unreliable and does not use it as evidence. Frame OCR is supplementary. `complete=false`.
