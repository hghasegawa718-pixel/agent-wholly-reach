# 1.6.221 — post/search discoveries now trigger real media reads

The 1.6.220 adapter returned public post and search metadata with signed media
URLs reduced to host, path and SHA-256. That protected query values but left a
gap in the rule that any discovered media must actually be acquired and read.

`--read-media` passes discovered CDN URLs, still only in memory, to the bundled
`research_media_full_read.py`. It downloads the bytes, extracts stream facts,
frames, contact sheet and audio or the original image, then stores only the
hash-bound reader receipt. Signed URL values are not written to the result or
to stdout. The default budget is two items per run and can be raised explicitly.

Live receipt: `live-receipts-1.6.221/instagram-public-graphql-media-1221/post-b`.
The post route discovered 17 public CDN media references; with a budget of two,
the video and one image were downloaded and read. The mp4 is 4,244,858 bytes
with SHA-256 `7e43fe52a374494fceae5a6e76927e5c55148bd4464b428c35aff06c1dfc08d0`,
matching the independently downloaded embed copy. Eight model-ready images were
directly viewed and summarised in `visual-observation-1221.json`. All results
stay `complete=false` because the media reader does not claim semantic review.
