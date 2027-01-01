# 公开来源工作流｜AWR 与 DRL 共享约定

这是强制工作流规范；CLI 入口还通过 `doctor.preflight()` 实际拦截缺失依赖。技能入口以当前 SKILL.md 为准，脚本参数以本仓登记和实际代码为准，案卷动作由当前工作台决定。三者冲突时停止相关动作，记录差异。旧版本说明、历史成功率和 README 示例不能覆盖当前约束。

## 强制第 0 步

任何业务动作、计划、查询、取件或写文件之前，先在技能根运行 `python -B awr.py doctor`（DRL 也可 `python -B scripts/drl.py preflight`）。逐项检查 `required_for` 的 `ok/source/detail/fetch_latest`；任何必需项 `false` 时停止，不得联网采集。由 agent 按当前 OS+CPU 从 `fetch_latest` 上游获取最新版，核验来源/摘要后安装到本机并重跑 doctor。入口层对非诊断命令自动运行同一 `doctor.preflight()`，失败返回 `PREFLIGHT_REQUIRED` 且 `executed=false, network_called=false`。不得绕过；重试前读取新诊断。

## 先确定动作

| 用户意图 | 首选 | 兜底与验收 |
|---|---|---|
| 找公开链接 | 站内关键词搜索 | 允许公开索引补缺或交叉发现，结果标候选；不能把其他站点噪声计入 |
| 只搜站内 | 支持该动作的 `--source direct` | 不支持时说明缺口。不得用精确账号、镜像或索引顶替 |
| 已知账号或链接 | 按平台、对象 ID 读主页或详情 | 校验规范 URL、作者、ID；别用同名对象、推荐卡或列表替代 |
| 评论、字幕、时间线 | 独立动作和条数预算 | 说明一级与回复、语言、时间、分页与截断；不推断全量 |
| 已保存材料 | 明确的本地输入与离线解析器 | 绑定对象、摘要与采集时间，历史记录不等于本轮实时验证 |
| 研究引用 | DRL 工作台取件 | 候选只指路，不是证据；保留失败项与复核状态 |

## 调度与停止条件

1. `audit` → `list` → `plan` → `show` → 执行 → `verify` 字段逐项检查 → `check`。只在 `--have` 声明实际拥有的事实类型。`check` 是格式检查，不代表联网、真实性或研究放行。详见[规划器合同](../../../capabilities/README.md)。
2. 只有 `candidate` 进入可执行候选。`manual`、`review`、`diagnostic` 是复核或诊断；`support`、`internal`、`maintenance` 由父入口或维护流程调用。`waiting_input` 补输入，`manual_gap` 记未覆盖，`recheck_required` 核合同，`blocked_by_facts` 停止相应网络动作。
3. `union` 可能查询多个来源，并非只在零命中时启动索引。需要严格顺序时，先单独 `direct`，普通空结果、壳页或入口失效且无访问限制时，按需要单独 `index`。使用不同输出目录。`find` 可能合并历史路由，不能当作只查站内的开关。
4. 只读、无个人登录态、无密钥、无身份轮换，不自动安装、不关闭 TLS 校验。普通临时传输错误在总预算内由适配器有限重试，上层不叠加；服务器要求等待时不抢跑。登录、验证码、拒绝、付费和限流立即停止该对象，既有结果可保留为部分结果。不要以换身份、代理、签名重放或索引请求继续受阻对象。
5. `HTTP 200`、空模板、启动成功或 `ok=true` 都不足以验收。检查 `attempts`、`scope`、`via`、`sources`、`field_sources`、`boundary`、`stop_reason`、实际对象及数量。字段随适配器变化，缺失不补造。

运行时事实：`runtime_facts` 只反映经核验的本机工具，不是联网结果。`yt-dlp` 支持本仓经 SHA-256 校验的单文件、兼容虚拟环境、Termux、PATH 或隔离 Python 模块，不能用 `--have yt-dlp` 代替缺失依赖。通用运行时（Node、FFmpeg/FFprobe、Tesseract、Chromium、requests、Pillow、mdream/Crawlee）不随包分发；以 `doctor` 的 `fetch_latest` 上游来源为准，由 agent 获取最新原生版并验证。Whisper 等专用资产可使用包内固定版本。

## 结果口径

- `site` 是站内响应；`exact` 是精确账号；`index` 是第三方索引；`public_mirror` 是镜像；`historical` 是历史材料。合并后按字段看来源，多个来源的计数可能重叠。`native_rows` 是返回窗口内的原生行数，不是抓到的总数。
- `SEARCH_SHELL` 表示没读到结果，不代表没有结果；`INDEX_ONLY`、`EXACT_ONLY`、`MIRROR_ONLY` 不能表述成通用站内搜索成功。显式索引成功可交付候选链接。LinkedIn `site_listing`、`mixed_listing`、`index_only` 区分列表来源，均不等于职位正文。
- 最小交接：平台 / 查询或对象 / 动作 / UTC 采集时间 / 路由与来源 / 返回数及上限 / 原链接 / 失败原因与缺口 / 回执定位。禁止输出认证材料。没有独立证据时不承诺可用率。

## 维护顺序

检查当前工作树和旧例外 → 修改 DRL 共享源 → 仅同步选定脚本 → 两仓分别审查差异并按路径登记规范摘要 → 生成 `catalog` → `audit` 与 `catalog --catalog-check` → 隔离测试 → DRL `scripts/sync_roots.py --check`。新增文件先确认目标不存在或内容一致。不要批量认可未知哈希差异。测试、依赖、素材及历史快照不进入业务候选目录。
