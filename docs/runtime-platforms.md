# Agent Wholly Reach：按平台选择运行时

**先诊断，缺什么再装。** 普通文本读取和检索不用下载 Windows 整包。以下命令在本仓根目录执行；Windows 可将 `python3` 换成 `py -3`。本文说明预期操作，尚未完成跨平台真机测试，诊断通过也不代表目标网站一定可读。

```sh
python3 setup_runtime.py --check
```

默认只诊断，不安装。只有需要视频搜索、元数据、字幕或媒体下载，而且本机没有可用的 yt-dlp 时，才显式安装单文件：

```sh
python3 setup_runtime.py --install-yt-dlp
python3 setup_runtime.py --check
```

安装器按平台选择官方文件，使用[本仓 SHA-256 清单](../assets/runtime-tools/SHA2-256SUMS)校验。也可使用 `python3 setup_runtime.py --install-yt-dlp --from-file FILE` 从本地文件安装，校验失败不会替换原件。`--verify` 单独使用只校验本仓对应的 yt-dlp 文件。单文件安装不包含 FFmpeg、浏览器、语音或 OCR 模型。

## 各平台怎么做

| 平台 | 操作与限制 |
|---|---|
| Windows | 先检查；Git 已带 x64 版 yt-dlp。需要补装时用上面的单文件命令选择对应架构。只有 Windows x64 可使用下方历史整包。 |
| macOS | 准备 Python 3.10+，在终端进入仓库运行检查；需要时安装官方通用 Python zipapp。合并音视频或抽帧时另备原生 FFmpeg/ffprobe。 |
| Linux | 在可写的仓库目录运行检查；需要时安装同一 Python zipapp。按发行版安装所需的 FFmpeg/ffprobe，不用下载 Windows EXE、DLL。 |
| Android / Termux | 在 Termux 内用 `pkg install python` 准备 Python，把仓库放在 `$HOME` 下再检查；需要时装通用 Python zipapp，媒体处理另用 `pkg install ffmpeg`。不要依赖共享存储的执行权限。 |
| iOS / iPadOS | 不假设本机能启动外部进程或运行桌面版二进制。本项目不支持本地 CLI，跳过本机安装，由用户在受信任的电脑上执行同一命令，手动移交非敏感结果。 |

普通 Android 应先使用 Termux 或外部执行。外部执行不自动连接远程主机，不同步凭据、浏览器配置或私有材料。只为使用 yt-dlp 无需下载另一技能。

## 资产大小与用途

下表按本仓盘点，单位 MiB（1 MiB = 1,048,576 字节），按文件大小计算，不是额外下载量。Git 已跟踪的内容正常检出后无需另下；历史整包内有重叠项。

| 资产 | 约 MiB | Git 跟踪 | 何时使用 |
|---|---:|---|---|
| `assets/runtime-tools/yt-dlp.exe` | 22.5 | 是 | Windows x64 视频工具；其他平台无需执行此文件。 |
| Whisper base、tiny、运行程序及原始 ZIP | 246.8 | 二进制否，来源说明是 | [媒体精读](../scripts/runtime/research_media_full_read.py)在成功提取音轨后默认用 base（141.1）转录前 60 秒；只读文本、取字幕无需。 |
| Tesseract 及语言数据 | 52.7 | 二进制否，许可证和清单是 | 媒体精读默认尝试图片与视频帧英中 OCR；缺失时没有 OCR 补充文本。 |
| Playwright 模块压缩包 | 3.2 | 否 | 部分浏览器适配器使用；不包含 Node、浏览器或 FFmpeg 本体。 |
| 携程公开评论归档 | 15.7 | 是 | [携程适配器](../scripts/adapters/ctrip/research_ctrip_comments.py)默认尝试合并匹配的历史记录，不是通用缓存。 |
| Scrapling 运行时 | 272.1 | 否 | 历史整包清单中的可选网页解析环境，不是所有检索任务的前提。 |

**重复不等于已删除。** 两技能各自保留本仓媒体运行时。当前精读不默认使用 tiny（74.1 MiB）；原始 Whisper ZIP（8.7 MiB）与解压目录并存。两者仍列在整包清单中。`assets/live-receipts-*` 是历史回执，不在 Git 或整包中，普通使用无需下载；复核前先确认归档需求。

## 仅限 Windows x64：历史 v3.1.0 整包

[整包清单](../runtime-manifest.json)含 2,747 项，单个 ZIP 为 358.17 MiB，解压后约 617.3 MiB。只在确需复现完整离线环境时使用；建议在独立副本中安装，避免覆盖已有版本。缺少可选组件会导致整包检查不通过，不等于普通读取不可用。

```sh
# 只检查整包文件存在性与大小
python3 setup_runtime.py --windows-pack --check
# 只核验整包文件 SHA-256
python3 setup_runtime.py --windows-pack --verify
# 明确需要整包时才执行安装
python3 setup_runtime.py --windows-pack
```
