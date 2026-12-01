# ASR 运行时来源

本目录提供离线语音转写能力，供 `research_media_full_read.py` 使用。

| 文件 | 来源 | SHA-256 |
| --- | --- | --- |
| `whisper-bin-x64.zip` | https://github.com/ggml-org/whisper.cpp/releases/download/b5907/whisper-bin-x64.zip | `ecca07b277d943e9b9f4712856a144b857271a6b333104e511e1988e80db582b` |
| `ggml-tiny.bin` | https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-tiny.bin | `be07e048e1e599ad46341c8d2a135645097a538221678b7acdd1b1919c6e1b21` |
| `ggml-base.bin` | https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.bin | `60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe` |

`whisper.cpp` 为 MIT 许可；模型由 OpenAI Whisper 权重转换为 ggml 格式。这里只记录来源与哈希，不声称私有模型或在线服务。转写始终在本地进行，不发送音频到第三方，不读取 Cookie/令牌/profile。