# Direct media review first, OCR as evidence (1.6.209)

The model can inspect images and extracted video frames directly. This release makes that the mandatory route: `research_media_full_read.py` now emits a `visual_review` block with absolute local paths and Markdown image strings for the original image, extracted frames and the contact sheet, plus video and audio paths. The research agent must call `view_image` on every listed image before drawing conclusions. OCR is retained only as supplementary text evidence, never as a substitute for seeing the media.

## Runtime provenance

- Engine: Tesseract 5.5.3.20260724 Windows x64, extracted from the official GitHub release NSIS installer with 7-Zip 26.05. The installer was never executed and no system installation is required.
- Installer: `https://github.com/tesseract-ocr/tesseract/releases/download/5.5.3/tesseract-ocr-w64-setup-5.5.3.20260724.exe`, SHA-256 `bee9e3434bd94fd65387d9be28cd467a41f61b1275383b55b0f59a1331270ae4`.
- Language data from `tessdata_fast`: `eng.traineddata` SHA-256 `7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2`; `chi_sim.traineddata` SHA-256 `a5fcb6f0db1e1d6d8522f39db4e848f05984669172e584e8d76b6b3141e1f730`.
- License: Apache-2.0; both license texts are included under `assets/runtime-tools/ocr/licenses/`.
- Full file-level manifest: `assets/runtime-tools/ocr/ocr-runtime-manifest.json`, SHA-256 `6a80e385c904b530242a7275fef342526d226878876bc68adcde06fd5360997e`.

Adapter SHA-256 `57f5c13cc46090da9c44f3aeefac61cb1d94c866bf860b3462f0a53475720077`. `--local-file` re-reads bytes retained by an earlier receipt, so media can be visually reviewed again without a second network request. OCR uses PSM 6 for standalone images and PSM 11 for sparse video-frame text. Text is limited to 12,000 characters per item and saved both inside the receipt and as a separate UTF-8 file.

## Actual direct visual read

Two public X media items retained in the 1.6.208 receipts were re-read locally at the fixed egress context. No login, cookie, token, browser profile, CAPTCHA bypass or identity rotation was used.

- X image `http://nitter.mie.foundation/pic/media%2FHTViiR7XoAEdbkH.jpg`: 70,233 bytes, SHA-256 `6fadf9f1a31a33cee4b7700fb5ffb782f15d9303ffea259ef23ff84ddb47d768`. Receipt `assets/live-receipts-1.6.209/media-visual-image-1209/media-full-read-result.json`, SHA-256 `3eacb7215c9ed073f756e18e467e4f42d06e9d8422b401270d3b790764a21914`.
- X direct MP4 `http://nitter.mie.foundation/pic/video.twimg.com%2Ftweet_video%2FHUrcYzHWQAEajXL.mp4`: 241,080 bytes, SHA-256 `e723daed16bc10176b4b60c404f5e206466ed54d967b12fdf7d09f37aadf44e4`. Two frames and a contact sheet were extracted. Receipt `assets/live-receipts-1.6.209/media-visual-video-1209/media-full-read-result.json`, SHA-256 `c86d79808c9ad139dacfce39bdda35d55c7112a9dc93c491d9d27e769b419810`.

I called `view_image` on the image and both extracted frames. The image is a dark-blue graphic headed “The new jobs economy is here” with 2M new jobs, forward-deployed roles up 226%, AI forensic analyst roles up 169% and AI safety roles up 91% globally. Frame 1 shows a LinkedIn Dashboard Performance tab with Total followers 19,032 (+4%), Profile viewers 2,744 (+3%), Search appearances 369 (+41%), newsletter subscribers 237 (+6%) and post impressions 8,941 (+131%). Frame 2 shows the Monetization tab with Creator Marketplace eligibility, In-Stream Ads and Premium advice offers. This visual read is recorded in `assets/live-receipts-1.6.209/visual-review-observation-1209.json`, SHA-256 `43098fc08bdcd985a0191dc80a4fc13e5a2bb1455701b2ad8bf53c383b099366`.

`complete=false`. The frames are a bounded sample and the displayed text is evidence from those frames only. OCR text remains as a secondary check.
