# 离线音频转写入包（1.6.195）

1.6.194 的媒体链路已经能下载视频、抽帧和提取音频，但没有语音转文字。本版把 `whisper.cpp` 的 CPU 版可执行文件和两个 ggml 模型放入 `assets/runtime-tools/asr/`，来源与 SHA-256 见同目录 `ASR-SOURCES.md`；转写完全在本地进行，不发送音频、不读 Cookie/令牌/profile。

`research_media_full_read.py` 新增 `--asr-seconds`（默认 60）。音频抽取后自动转成 16 kHz 单声道 WAV，用 `ggml-base.bin` 转写并保存 `transcript.txt`；结果回执同时记录模型名、秒数、文本和哈希。 tiny 模型也随包保留，便于低资源回退。

公开 B站视频 `BV1GJ411x7h7` 实测前 30 秒转写得到 `There are no strangers to love / You know the rules and so do I` 等歌词，说明音频信息已经可读；但这只是有界窗口，且识别可能有误，结果仍 `complete=false`。回执 SHA-256 `5cb622b6c0904e75341a2bc42313139fd00201f94ea3c3d8d0d384c0ca999ed9`，转录 SHA-256 `5168335906b2888d63d3b6e12c93a53b4365a7979baa1edb181d54509aaf081c`。