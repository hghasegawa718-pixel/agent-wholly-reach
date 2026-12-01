# yt-dlp 独立运行时入包（1.6.192）

此前插件只在本机 PATH 或私有 venv 里寻找 `yt-dlp`，包内没有该工具，换机后会退化为“未找到”。本版把官方发布的独立二进制 `yt-dlp.exe` 放入 `assets/runtime-tools/`，并附官方 `SHA2-256SUMS` 与 Unlicense 文本。二进制 SHA-256 `f5389d3698ecde4ef06f4e6b1ce0294fe9ac1396228c8990b8d3416d6d177a7d`，与官方清单逐字一致；`--version` 返回 2026.10.26。

`research_video_ytdlp.py` 的 `default_ytdlp_executable()` 现在优先使用包内独立二进制，找不到才回退到私有 venv/PATH。线上实测 YouTube `dQw4w9WgXcQ` 的 metadata 模式返回 `metadata_only`，info JSON 321466 字节、SHA-256 `c3effdaaa18fa4a29f85c04d56a090a3f9fa45620858fc41bad566a17736cb30`，命令返回码 0。回执在 `assets/live-receipts-1.6.192/ytdlp-bundled/`。

不登录、不读 Cookie/令牌/profile，未下载视频文件；这是媒体元数据证据，视频正文和评论仍需语义审读，`complete=false`。