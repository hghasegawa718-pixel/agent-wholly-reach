# X、Facebook 和 TikTok 专项 CLI：运行条件和证据边界

下列四个适配器使用 `scripts/adapters/_special_cli.py` 调用本仓 `portable_runtime.resolve`。**能找到文件、能显示帮助或版本、离线分类成功均不是站点动作实测通过。** 此次未联网取件。

| 脚本（相对 scripts/adapters） | 预期上游及精确版本 | 显式路径变量 | 相应的预审裸文件 SHA-256 变量 |
|---|---|---|---|
| `x/research_x_cli.py` | tamnd/x-cli 0.5.0 | `AWR_X_CLI` | `AWR_X_CLI_SHA256` |
| `facebook/research_facebook_cli.py` | tamnd/facebook-cli 0.3.0 | `AWR_FB_CLI` | `AWR_FB_CLI_SHA256` |
| `tiktok/research_tiktok_cli.py`、`tiktok/research_tiktok_cli_meta.py` | tamnd/tiktok-cli 0.2.1 | `AWR_TT_CLI` | `AWR_TT_CLI_SHA256` |

## 安装前提

- Windows x64 的 DRL 工作副本有三项本仓资产；AWR 工作副本没有，不能默用相邻仓库。内置程序必须匹配代码固定摘要；X、TikTok 还要匹配发布清单。路径变量存在但配置无效时直接失败，不再选内置副本。
- 对于没有可用内置文件的主机，请由维护者先核实对应项目、版本、发布来源、许可、架构、只读接口及裸文件摘要。然后在当前进程环境成对设置上表中的变量：本仓 assets 外单个可信原生文件的绝对路径和独立核验的 64 位十六进制摘要。不要将归档包摘要当作可执行文件摘要，不能给未知同名文件就地算摘要后直接信任。显式配置是操作者作出的信任决定，不是上游签名验证。
- 解析器不搜索 PATH 上的 `x`、`fb`、`tt`，不执行脚本包装器、同名替身、外来格式或不匹配的架构。只在实际执行且显式文件已经通过静态检查后，才在隔离的临时配置目录中运行限时 5 秒的 `--version`，要求精确匹配。`_cli_unsupported_platform` 表示宿主受限；`_cli_missing_or_untrusted` 表示缺失或未通过验证；`_cli_version_mismatch` 和 `_cli_version_unverified` 不能作为可用入口。不会自动安装或编译。
- macOS、Linux 需要相应架构的 Mach-O、ELF；Termux 需要运行时认可的 Android 原生 ELF，普通 Linux 包和 `.apk` 后缀不能证明兼容。三者均未做实机测试。iOS/iPadOS、非 Termux Android 不作为本地专项 CLI 执行端。非 Windows 不启动 PE，包括改名后的 PE。
- 显式配置的 TikTok 元数据请求失败即停，不追加旧版其他来源；Facebook 显式入口遇命令错误停止后续命令。既有内置 TikTok 元数据路径保留历史分支，不据此宣称其遇边界即停。遇访问限制应停止该对象，不应切换来源重试。

## 本地证据和缺口

| 工具 | Windows x64 本次实际验证 | 源码或原生替代评估 |
|---|---|---|
| X | `classify` 对虚构 URL 离线输出正确的 tweet 类型、ID 和规范地址；适配器 JSONL 解析器提取成功。未读取帖子。 | DRL `assets/x-cli/manifest.json` 记载 AGPL-3.0；`x-cli-0.5.0-source.tar.gz` 实测摘要与清单一致。包含 `cmd/x/main.go`、`go.mod`、`go.sum`，未见 `vendor/modules.txt`。归档目录后缀 `85d6698` 与发布清单 `ff9aa9e` 不同，本机未发现 Go，不能证明离线可复现构建。独立 Python `x/research_x_syndication_timeline.py` 只覆盖公开时间线窗口，不能替代全文、线程等所有动作。 |
| Facebook | `id` 仅离线分类 `LocalFixture`，经适配器调用与解析确认为 handle。未取帖子、评论或反应。 | DRL `assets/facebook-cli/README.md` 说明 Go 源码及 Linux/macOS 发行渠道，资产目录未见对应源码、发行文件或其可执行文件摘要。`facebook/research_facebook_public.py` 仅公开主页，不等价于帖子及评论。 |
| TikTok | 实测 `tt version 0.2.1` 与配置摘要校验。视频与评论无本机离线业务证据；合成记录测试只验证 Python 解析与回执。 | DRL `assets/tiktok-cli/checksums.txt` 有 Darwin、Linux 归档摘要，不是裸文件摘要。未见本地对应源码或可执行文件。`tiktok/research_tiktok_comments.py` 针对有界评论，不替代视频详情或整套 CLI。`tt replies` 要求两个位置参数，而现有适配器只有一个 target，不能计为已验证。 |

以上独立 Python 适配器只做职责范围审阅，不自动改道。是否可选须重新检查本仓对应对象、动作、依赖和停止条件。所有远端动作和未列明的系统/架构均未验证。

## 复验

在技能根、临时用户目录下运行 `python -B -m pytest -p no:cacheprovider -q -rs tests/test_special_cli_portability.py`。原生用例只使用当前仓已锁定的 Windows 资产及其临时副本；缺失时明确跳过。其他用例验证失败不启动、版本错误、收到错误后停止、参数构造与回执，不作为跨主机实测证据。
