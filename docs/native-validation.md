# 原生适配器验证（离线夹具）

证据单位是 **仓库版本 × 真实宿主 × 架构 × 具体动作**。只在目标机器上运行，不使用容器模拟、QEMU、伪造环境变量或强制替换宿主。`--expect-host` / `--expect-arch` 只校验，不改变发现结果。工作流定义、单测、安装成功、`--help` 或只发现可执行文件都不算通过。

## 验证范围

| 动作 | 实际执行和断言 |
| --- | --- |
| `local_excerpt` | 启动 YouTube 字幕适配器 CLI，读取带中文和空格路径的合成文本，验证输入哈希、零网络计数及 `[3,6)` 秒唯一片段。来源 URL 只是头部校验字段。 |
| `read_media` | 导入本仓知乎盐选适配器及其 `requests` 依赖，只调用 `read_media`，用真实 FFprobe 解析 16 kHz 单声道 PCM WAV，核对编码、大小与哈希。 |
| `local_av_extraction` | 由 FFmpeg 合成 1 秒无声画面和静音音轨。媒体适配器用 `--local-file` 读取，验证本地采集标记、双流、两帧、联络表和音频文件的哈希，再用 FFprobe 验证抽取的 AAC 时长。 |

夹具由脚本在临时目录生成并清理；运行时重定向用户目录及状态目录。只使用测试数据，不连接站点、不读取用户导出、不启动浏览器。**不证明**远端接口、检索、登录、OCR、转写、其他适配器、整个平台或其他设备可用。没有原生回执的组合保持未验证。

## 桌面与 CI

在可信检出目录的根下执行。需要 Python 3.10+、当前隔离解释器可导入的 `requests` 2.x，以及 PATH 中同架构的 `ffmpeg`/`ffprobe`（含 lavfi、MPEG-4、MJPEG、AAC）；推荐独立虚拟环境。不要安装仓库自身或历史依赖包。依赖安装是准备工作，可用系统包或本地 wheel，与离线验证分开。

```text
python -B -I tests/test_native_adapter_smoke.py
python -B -I tests/native_adapter_smoke.py --output native-report.json
```

第二条命令可追加例如 `--expect-host windows --expect-arch x64`。输出路径必须是新文件，建议放在仓库外。保留输出、对应仓库和提交 ID（有本地修改时另记差异）。每一行 `actions` 按适配器和动作单独判读；只有全部动作均 `PASS`、总状态 `PASS` 且退出码为零才通过。依赖缺失、异常、超时或结构不符会失败，受限或宿主不匹配为 `UNVERIFIED` 且退出码非零。没有报告也不能算通过。

在 GitHub Actions 手动运行 **Native adapter fixtures**（只用 `workflow_dispatch`），选择已审查的版本。矩阵分别使用 Ubuntu 24.04 x64、Ubuntu 24.04 ARM64、macOS 15 ARM64 和 Windows 2025 x64 原生 runner；不对不可用的 runner 做架构回退。准备阶段从系统包管理器和 PyPI 安装 FFmpeg 和 `requests`，不安装仓库包。每项独立上传 `native-<runner>-<commit>-<attempt>` 中的 JSON，保留 14 天。失败也尝试上传。排队、取消、未运行、准备失败、缺失产物或跳过均不可认定通过。只上传测试摘要，不上传工作目录或原始输出。

## Android / Termux 真机

在设备上的原生 Termux 终端（不是 proot 或桌面 Linux）准备依赖。使用 Termux 私有可执行目录，保留真实 `PREFIX`。不要把 Python 包仅安装在 user site；`-I` 不加载它。

```sh
pkg install python ffmpeg python-pip
python -B -m venv "$HOME/native-check-venv"
. "$HOME/native-check-venv/bin/activate"
python -B -I -m pip install 'requests>=2.32.5,<3'
# 切到本仓根目录，再离线执行；按实际 CPU 选择架构，此处为 ARM64。
python -B -I tests/test_native_adapter_smoke.py
python -B -I tests/native_adapter_smoke.py --expect-host termux --expect-arch arm64 --output "$HOME/native-$(date +%s).json"
```

若应用或系统禁止子进程，不要改变安全设置来获取绿灯，记录为未验证/失败。不能把 GitHub Linux ARM64 的结果记作 Android。

## iOS / iPadOS：只验证限制并手工交接

在真机允许的本地 Python 环境中打开本仓；如宿主支持文件执行，可在该解释器中运行以下代码，不需要 shell、安装器或子进程：

```python
import runpy
smoke = runpy.run_path('tests/native_adapter_smoke.py')
print(smoke['run'](expect_host='ios'))
```

应看到实际识别为 `ios`、`local_policy=restricted`、空动作列表、`handoff=manual_trusted_host_required`，总体始终 **不是通过**。未识别出 iOS 或解释器无法运行时，只记录限制未验证，不能模拟。若发现非预期工具执行能力，停止并核查宿主策略。

由使用者选择并确认可信外部机器，手工传递仓库版本和上述离线指令即可，无需交付设备文件、密钥或个人资料。对方核对版本后在其真实宿主重新生成夹具、运行并返回 JSON。核对版本、宿主、架构及每项结果；将外部回执单独归在实际执行机器名下，**不作为 iOS 本地执行证据**。脚本不发起任何交接连接。



## DSH Go 本机 Ubuntu rootfs（2027-01-01）

设备：DSH Go 2.3.2（Android 17 / arm64-v8a）。命令实际运行在 DSH Go 内置运行时 `r17-dsh0.3.0-rc.2-node24.22.3-ubuntu24.04.5` 的 Ubuntu 24.04.5 根文件系统内（aarch64、glibc 2.39、Python 3.12.15、Node 24.22.3、FFmpeg 6.1.1、Tesseract 5.3.4 chi_sim+eng）；App 诊断记启动方式为 `tawcroot`。这是内层 Linux rootfs，**不是 Android bionic/Termux，也不是远程 host**。`doctor` 的 `host` 为 `linux/arm64`，`runtime.kind` 为 `dsh-go-local-rootfs`。

- `python -B awr.py doctor`：ok=true；`whisper-cli` 来源 bundled（whisper.cpp 1.9.6 aarch64），`whisper model` bundled，`node mdream`、`node crawlee` health 通过；`python -B scripts/drl.py preflight` 为 ok=true（11 required）。
- 原生冒烟 `python -B -I tests/native_adapter_smoke.py --expect-host linux --expect-arch arm64 --output <新文件>`：`local_excerpt`、`read_media`、`local_av_extraction` 三项 PASS。
- 媒体：ffmpeg flite 合成 16 kHz WAV 走 `test_native_offline_asr_receipt` PASS；`test_native_offline_ocr_receipt` PASS。
- 浏览器：Chromium 1259（arm64）在 `~/.cache/ms-playwright/chromium-1259/chrome-linux-arm64/chrome`；`portable_runtime` 现在会自动发现该缓存路径（`source=playwright-cache`），设置 `AWR_TEST_LOCAL_BROWSER=1` 后 `test_real_browser_on_in_memory_dom_only` PASS（只跑本地 in-memory DOM）。
- 便携性套件（`test_portable_runtime`、`test_portable_doctor`、`test_native_media_runtime`、`test_browser_portability`、`test_special_cli_portability`、`test_portability_inventory`、`test_portable_installer`）：85 passed / 5 skipped / 24 subtests passed。
- 未验证：真实网站读取、Termux 原生、iOS、其他宿主与架构；这些组合保持 UNVERIFIED。

## 边界判读

- `READY` 的 `local_stdlib_entry_verified` 只表示指定宿主的登记、源码闭包和标准库入口通过离线核验，`functional_tested` 仍为 false；它不证明远端内容可读。带 `yt-dlp:` 的本地探针回执同样只证明受摘要约束的工具能解析合成 JSON。
- `plan` / `route_text` 的 `have` 和 `runtime_facts` 只有在当前登记、依赖和摘要仍有效且存在本地探针回执时才列入 `yt-dlp`。仅从随附文件、PATH 或模块发现它，不再写入可用事实；用户自报 `--have yt-dlp` 也不能替代核验。
- 规划器的 needs 和路由的 action 标签是能力语义，不保证等于 argparse 实参。实际执行、`check` 和 doctor/channels 的自检只接受脚本声明过的 action/mode 取值或子命令；声明为必需却未提供时返回 `UNVERIFIED / missing_cli_action`，把路由描述词当 `--action` 时返回 `UNVERIFIED / unknown_cli_action`。不会为此启动适配器，也不会把 argparse 失败记成执行结果。
- 本机 Windows 定向回归不等于 Linux 通过。在 Debian WSL2 的真实 x86_64 主机上补齐 Linux 原生依赖（Python 3.13.5、requests 2.32.3、FFmpeg/ffprobe 7.1.6、Node v22.23.5（另保留 Debian Node 20.19.2）、Chromium 156、Tesseract 5.5、Pillow 11.1）及经 SHA-256 核验的 `yt-dlp` 后，两仓 `native_adapter_smoke.py --expect-host linux --expect-arch x64` 三项均为 PASS（字幕窗口、WAV/FFprobe、本地 AV 抽取与 AAC 复检）。DRL 的 `test_browser_portability.py` 默认 16 通过、另以 `AWR_TEST_LOCAL_BROWSER=1` 运行临时离线 Chromium DOM 1 通过；AWR 同文件在 opt-in 下 17 通过。DRL 的 Linux `test_native_media_runtime.py` 10 通过、1 跳过，OCR 真实回执通过；AWR 的媒体/便携路由同批测试 48 通过、2 跳过。Linux 上显式 `probe=True` 的 yt-dlp 合成 JSON 验证为 READY；补齐 npm 校验的 `@mdream/rust-linux-x64-gnu@2.2.1` 后 mdream 本地转换通过，Crawlee 实际 Node 22 模块加载健康检查通过。依赖是环境准备，不等于其他宿主通过；默认 planner 仍不把未探测媒体工具算作 READY。macOS、Ubuntu CI runner、Linux ARM64、Android/Termux 真机和 iOS 真机仍未验证；两仓已将经 SHA-256 核验的 whisper.cpp b5907 Linux x64 CPU 运行库（`whisper-cli`、`libwhisper`、`libggml*`、CPU 后端）直接封装在各自 `assets/runtime-tools/asr/whisper-linux-x64`，优先于 PATH 解析并核对 CLI SHA-256；移除系统 `/usr/local/bin/whisper-cli` 和 `/opt` 临时安装、PATH 中无 whisper-cli 后，两仓在 Debian WSL 上用本地 SAPI 生成的合成中文 WAV 实跑 `test_native_offline_asr_receipt` 均 PASS（DRL 10.35s，AWR 14.99s），doctor 报告来源 bundled。Windows 两仓继续使用包内 `asr/whisper/Release` 与 `ggml-base.bin`，同一真实转录测试 PASS。ASR 仍仅限该合成夹具与本地模型，不证明其他平台或真实录音质量。macOS、Linux ARM64、Termux 需自行选择对应原生 whisper-cli/model，本次没有这些真机回执。


## 专用资产与通用依赖边界

包内只保留高度专用、需固定版本/摘要的资产：Whisper（Windows x64 与 Linux x64 CLI、所需库及 ggml-base）、固定摘要的 yt-dlp、OCR 语言数据及专用 vendor 模块。Node、FFmpeg/FFprobe、Tesseract、Chromium、requests、Pillow 等通用运行时**不随 skill 打包**：`doctor` 逐项诊断 `ok/source/detail`，并在通用项给出 `fetch_latest` 上游来源提示；agent 按当前 OS/架构读取上游最新版说明、拉取原生发布物并核对来源/摘要，安装到本机后再运行 doctor。doctor 本身只做只读诊断。此前“全量封装通用运行时”的方案未发布、已撤回。验证记录的最终口径以本文件和 SKILL.md 为准。
