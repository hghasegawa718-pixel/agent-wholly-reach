# Mandatory video audio and ASR evidence (1.6.206)

The mandatory media rule requires every video site to actually acquire the video and read its information. This round exercised that path end to end on the public URL `https://www.youtube.com/watch?v=dQw4w9WgXcQ` at the fixed egress, with no login, cookie, token, browser profile, CAPTCHA bypass or identity rotation.

## First run: stream-copy boundary

The first run downloaded a 9,100,498-byte WebM file, extracted four frames and saved three subtitle tracks. Stream-copying the audio into `audio.m4a` produced a zero-byte file and the receipt records `audio=null`. Receipt SHA-256 `39acae81aca508a4ed95f85e61ebe818158433d0e78b5b598a89ccc0f16ca0f5`. This is a real interface-level boundary for that extraction method; it is not a claim that the video lacks audio.

## Fix and second run

`research_media_full_read.py` now re-encodes audio to AAC at 128 kbit/s instead of copying an incompatible source codec into an M4A container. Script SHA-256 `68db0c962529b8f12e35cddcac35964c822e409adfcbc2441e8b2773ff84d0d1`.

The second run downloaded a 9,100,498-byte WebM file (SHA-256 `52a8f92ec1aa120704df30dec4b1cbd6c702e60bdb8a6fc758079b7ee62c63ce`), extracted four frames, saved three subtitle tracks, produced a 3,481,964-byte AAC audio file (SHA-256 `7158179e097033abf3cf074575cf6374b0811bf4aec542833b817ea4c4254c08`) and ran the bundled `ggml-base.bin` whisper.cpp model for 30 seconds. The local transcript is 154 bytes with SHA-256 `9b9f42c26bd710fff8c42a2f499758f9ca210a3671e28e383e4ea48e54a6bb72`; it begins `(upbeat music) There are no strangers to love`. Receipt SHA-256 `8b53606d13f504ef8ca5e883d357dd84825464d5b661d9606fa46f21d8f102a5`.

All raw files, frames, subtitles, audio, ASR WAV and transcript are retained in the packaged receipts. `complete=false`: this is one bounded video under explicit size and duration budgets, and the research agent must still review the media semantically.
