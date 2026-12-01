# Direct X media acquisition (1.6.207)

The mandatory media rule requires that media discovered in social receipts be acquired and read, not merely counted. This round ran the discovery adapter on the saved X RSS receipts from 1.6.205 at the fixed egress `http://127.0.0.1:7890`, with no login, cookie, token, browser profile, CAPTCHA bypass or identity rotation.

Discovery found 1694 unique candidates: 1432 X status pages and 262 direct media URLs. The first run processed six candidates in raw order and acquired four images; a thumbnail and an MP4 failed through the yt-dlp route. Receipt SHA-256 `355e76215e2236f3d1f3ed3adeeff4456eb82c8601a93047923afb7ffa16ff9f`.

Two fixes were added. `research_media_discovery_enforce.py` now sorts direct media before video pages; SHA-256 `0f6ed204419109c89c56ecd8c58f794ff29b2e407a3edc59c6bbbdb415a59c4d`. `research_media_full_read.py` now downloads direct video/audio URLs with an explicit size cap before falling back to yt-dlp; SHA-256 `b1328b247548b8df406f0a5306496ed991c5ee127b3e6db6f006b3e00c2db0e9`.

A dedicated direct MP4 run downloaded 241,080 bytes (SHA-256 `e723daed16bc10176b4b60c404f5e206466ed54d967b12fdf7d09f37aadf44e4`) and extracted two frames. Receipt SHA-256 `75f927e41e02ddb278f0722a562d9cad3c15812397f952c24c16880a3c8e7700`.

The second discovery run acquired all six bounded candidates, including that MP4, with all processed rows marked `direct_media`. Receipt SHA-256 `9981069f7fe8bed22251f6a9a091099aa8ab31d4a7630c0b378f44679897d933`.

`complete=false`. Six items are a bounded budget, not the full 1694 candidates or a full X media set. Signed URLs are skipped without persisting their values. The research agent must still review image and video content semantically.

The direct MP4 receipt records `download_status=direct_download`.
