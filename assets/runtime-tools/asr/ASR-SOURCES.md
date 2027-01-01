# ASR 运行时来源

本目录提供离线语音转写能力，供 `research_media_full_read.py` 使用。

| 文件 | 来源 | SHA-256 |
| --- | --- | --- |
| `whisper-bin-x64.zip` | https://github.com/ggml-org/whisper.cpp/releases/download/b5907/whisper-bin-x64.zip | `ecca07b277d943e9b9f4712856a144b857271a6b333104e511e1988e80db582b` |
| `ggml-tiny.bin` | https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-tiny.bin | `be07e048e1e599ad46341c8d2a135645097a538221678b7acdd1b1919c6e1b21` |
| `ggml-base.bin` | https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.bin | `60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe` |
| `whisper-linux-x64.tar.gz` | https://github.com/ggml-org/whisper.cpp/releases/download/b5907/whisper-bin-ubuntu-x64.tar.gz | `a6199027fe5b4239c84171d2bca4c0ff44ec86a515494d5a39b237b212d429bd` |
| `whisper-linux-x64/whisper-cli` | 从上述官方发行包解出；同目录保留所需 `lib*.so*`（`$ORIGIN` 加载） | `83dc7b79be42a240583f83ee7f8ebfe7b5e06b527a8f217c18a1d4101d215dff` |

Linux x64 包内二进制由 `portable_runtime.resolve('whisper-cli')` 优先于 PATH 解析，按可执行文件 SHA-256 核验；`AWR_WHISPER_CLI` 显式路径覆盖仍按原规则优先。解压时不保留无关测试程序；共享库随 CLI 放在 `asr/whisper-linux-x64`。Windows x64 继续使用 `asr/whisper/Release/whisper-cli.exe`。模型仍需 `ggml-base.bin` 的固定摘要；不因为同目录存在就信任。

`whisper.cpp` 为 MIT 许可；模型由 OpenAI Whisper 权重转换为 ggml 格式。这里只记录来源与哈希，不声称私有模型或在线服务。转写始终在本地进行，不发送音频到第三方，不读取 Cookie/令牌/profile。
| `whisper-bin-ubuntu-arm64.tar.gz` | https://github.com/ggml-org/whisper.cpp/releases/download/b5907/whisper-bin-ubuntu-arm64.tar.gz | `da2e86ac058e1db0281167355428665b82c0d92e4506d186a3894bec55ceefef` |
| `whisper-linux-arm64/whisper-cli` | 从上述官方发行包解出；同目录保留所需 `lib*.so*`（`$ORIGIN` 加载） | `33f12cea6be50d77133f34c065c5cbf8bd85af585c037d8f03011b9f365a532c` |

ARM64 包由 `portable_runtime.resolve("whisper-cli")` 在 `("linux","arm64")` 优先返回，Windows/Linux x64 同样保持固定摘要。DSH Go 的内置 Ubuntu rootfs（aarch64/glibc）可用该包；外层 Android bionic/Termux 不直接加载它。
