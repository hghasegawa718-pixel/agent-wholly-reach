# X media budget 24 (1.6.208)

The direct-media route from 1.6.207 worked on six bounded candidates. This round raises the default explicit budget from 10 to 24 and reruns the same acquisition on saved X RSS receipts from 1.6.205 at the fixed egress `http://127.0.0.1:7890`. There is no login, cookie, token, browser profile, CAPTCHA bypass or identity rotation.

Discovery again found 1694 unique candidates: 1432 X status pages and 262 direct media URLs. Because direct media is prioritized, all 24 processed candidates were `direct_media`. All 24 were acquired: 22 images and 2 MP4 videos. The two MP4 files were 241,080 bytes (SHA-256 `e723daed16bc10176b4b60c404f5e206466ed54d967b12fdf7d09f37aadf44e4`) and 284,369 bytes (SHA-256 `a41f81465da39bbd827685326dfd96e3446abc21225a2be82430dba7ed27bf0a`), with two extracted frames each. Total acquired media bytes were 3,013,312 across 24 media files and four frames.

Adapter SHA-256 `5c22c835347bd2209a8df90c197fb7a7ed29be7d9bfc3a8389c4d0aa1208edff`. Discovery receipt SHA-256 `0a24e408c70b6cd03cbf4c73c4f8362c5784a463c87ac997735db56fa2d61ae4`. Raw images, videos, frames, result JSON, stdout and stderr are retained.

`complete=false`. Twenty-four items are an explicit budget, not the 1694 discovered candidates or a full X media set. Signed URLs are skipped without persisting their values. The research agent must still review image and video content semantically.
