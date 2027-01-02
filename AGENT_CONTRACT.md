# AWR 返回信封契约（agent 接口）

所有 `agent-wholly-reach` 数据命令返回**严格单行 JSON**（无 indent/换行；
agent 可安全逐行 `json.loads`。stdout 恒为 UTF-8，subprocess 读取须 `encoding="utf-8"`）。
以下字段在所有命令信封中存在：

## 通用字段（所有命令）

| 字段 | 类型 | 取值 | 含义 |
|---|---|---|---|
| `status` | string | `ok` / `empty` / `error` | 结果性质；**agent 判定首选此字段** |
| `ok` | bool | true/false | 兼容旧版；与 status 一致（ok↔ok, empty/error↔false） |
| `schema` | string | `awr-<entry>-v1` | 信封结构标识；见下表 |
| `result_count` | int | ≥0 | **唯一可信计数** = len(items/results)；含 --max 截断后的实际行数；无 items 的命令用其计数字段 |
| `complete` | bool | 恒 `false` | 有界性标注：结果为公开样本，**非全量**，agent 不得当作穷尽 |

条件字段（仅适用时出现，非所有命令都有，见 `contract` 命令的 `conditional_fields`）：

| 字段 | 类型 | 出现条件 |
|---|---|---|
| `item_kind` | string | 仅数据命令（get/search/whois/...）；配置/诊断命令无此字段 |
| `error` | object | 仅失败时；**恒为 dict** `{"code": str, "hint"?: str}`，无 string 形式；code 恒为 UPPER_SNAKE（如 NEED_POST/ADAPTER_MISSING/NO_DATA） |

退出码：`0`=有数据（status=ok），`1`=无数据/边界（status=empty），`2`=系统/参数错误（status=error）。
agent 可只读 JSON 的 status，退出码供 shell 编排。

## 空结果诊断（status=empty 时）

`status=empty` 时看 `stop_reason`（可能为 null）判断原因——这些是**边界/中立**，不是失败：

`NO_DATA`（匿名路由都试过但无结果）、`NOT_FOUND`（目标不存在）、`LOGIN_REQUIRED`/`NEED_LOGIN`
（需账号，AWR 默认免登录故不提供）、`PLATFORM_BLOCKED`/`PROTECTED`/`ACCESS_DENIED`
（平台结构性封锁）、`RATE_LIMITED`/`BUSY`（临时限流，可稍后重试）、`EMPTY`、
`VISIBILITY_UNCONFIRMED`（可见性不明）。

`stop_reason` 属于边界码时 status=empty/exit=1；其他未知错误码才是 status=error/exit=2。
`walls` 命令列出各平台的已知结构性边界；`contract` 命令的 `boundary_codes` 字段给出机器可读的完整边界码列表，`error_codes` 字段给出全部 UPPER_SNAKE 系统错误码。

## 各命令 schema 与 item_kind

| 命令 | schema | item_kind | items[] 主要字段 |
|---|---|---|---|
| `get`/`read` | `awr-get-v1` | `content` | id, kind, text(预览), text_full_file, title, url |
| `get-many` | `awr-get-many-v1` | `read_result` | results[]: 每条是完整 get 信封(+url)，或 --brief 精简 |
| `search` | `awr-search-v1` | `paper` | id, title, authors, url, source, citations, snippet(400字摘要) |
| `find` | `awr-find-v1` | `search_hit` | id, source, title, author, url, snippet, views, likes, published + platforms_summary |
| `whois` | `awr-whois-v1` | `identity` | site, handle, uid, url, source |
| `email` | `awr-email-v1` | `site_hit` | site, registered, ... |
| `domain` | `awr-domain-v1` | `subdomain` | sample_subdomains, mail_servers(非 items 结构) |
| `feed` | `awr-feed-v1` | `feed_entry` | id, title, url, text |
| `history` | `awr-history-v1` | `snapshot` | timestamp, url, status |
| `comments` | `awr-comments-v1` | `comment` | id, body, author, likes |
| `walls` | `awr-walls-v1` / `awr-walls-compact-v1` | — | walls[]: platform, status, reliability |
| `channels` | `awr-channels-v1` / `awr-channels-compact-v1` | — | channels[]: name, level, actions, script |
| `version` | `awr-version-v1` | — | version 字符串 |
| 宿主受限（仅诊断） | `awr-runtime-v1` | — | error.code=UNSUPPORTED_PLATFORM；只允许离线诊断与路由 |
| `contract` | `awr-contract-v1` | — | 本契约的机器可读版本；`commands` 是 命令名→{schema,item_kind,flags,note} 映射，`common_fields` 恒有、`conditional_fields` 按需 |
| `resolve` | `awr-resolve-v1` | — | URL→platform/channel/routes，零网络开销 |
| `platforms` | `awr-platforms-v1` | — | 全部支持的 30+ 社媒平台与 3.0 一手源/定量领域 |
| `route` | `awr-route-v1` | — | 指定平台按五层访问阶梯（anonymous→official_api→authorized_session→user_client_bridge→licensed_service）排序的路线 |
| `boundaries` | `awr-boundaries-v1` | — | 逐边界实时就绪矩阵（调用 `research_access_doctor.py`） |
| `locate` | `awr-locate-v1` | — | `found` 仅表示找到可选 DRL；`scripts_root` 为实际脚本根，`using_bundled_scripts` 表示使用随包脚本，`standalone_ready` 表示随包入口与脚本目录存在。离线逐脚本核验用 `channels --check` |
| `analyze` | `awr-analyze-v1` | `analysis` | 一键将 URL 或 `.jsonl`/`.json` 转为 `comments.jsonl` 并跑定量分析与 `brief.md` |
| `check` | `awr-check-v1` | — | channel, script, platform, ok（脚本可运行性 live probe） |
| `doctor` | `awr-doctor-v1` | — | checks[]: name, ok, optional?, detail |
| `quota` | `awr-quota-v1` | — | verdict, rows, suggested_pages |
| `drift` | `awr-drift-report-v1` | — | history |
| `verify` | `awr-verify-v1` | — | platform, credential, result, tested |

> **实用导出选项**：`get`/`read`、`get-many`、`search` 默认严格输出单行 JSON；可显式加 `--format md|csv|jsonl` 与 `--save <文件>` 导出人类可读 Markdown、Excel 兼容 CSV 或直接喂给 `analyze`/`drl.py comments` 的 `comments.jsonl`。`get-many` 支持 `--file urls.txt`（或 `-` 标准输入）批量读入链接。

## get/search 附加字段（判断用）

| 字段 | 含义 |
|---|---|
| `login_free` | 该 URL 是否免登录可读（agent 编排前判断，配合 resolve） |
| `unique` / `returned` | 去重后 / 实际返回行数（正常场景与 result_count 一致） |
| `content_counts` | 各类型内容计数（帖/评论/文章等） |
| `stop_hint` | 边界原因的人类可读补充（机器判定用 stop_reason） |
| `documents` | 非正文的结构化数据（如元数据） |
| `output_dir` / `cache_hit` | 回执目录 / 是否命中缓存 |
| `body_preview` / `body_preview_chars` | 顶层正文预览（多为诊断用） |
| `budget_seconds` / `without_id` / `note` | 内部诊断字段，agent 通常忽略 |

## 正文取用（get）

`items[].text` 默认是 2000 字预览（`text_truncated=true`），全文在
`items[].text_full_file` 指向的 UTF-8 文本文件。`--full` 让 text 直接是全文。
`items[].text_sha256` 是全文 SHA-256（稳定内容寻址）——agent 去重/缓存用它，
**不要用随机变化的 `text_full_file` 路径判断内容是否相同**。`--full` 模式全文 inline，
同样带 `text_sha256`/`text_chars`（无 text_full_file），哈希与预览模式一致，可关联两种结果。

## 缓存

`search`/`get` 默认缓存（信封带 `cache_hit` bool，恒存在）。`--no-cache` 绕过。
缓存命中时若全文文件已被系统清理，会自动失效重取。缓存键含 schema 版本，
插件升级后旧条目自动失效。

## 升级阶梯 `escalation`（get / get-many）

`get` 撞到**对端拒绝**（`LOGIN_REQUIRED` / `PLATFORM_BLOCKED` / `RATE_LIMITED` /
`ACCESS_DENIED` / `PROTECTED` / `WALL_CAPTCHA` / `WALL_SECURITY_CHECK`）时不再只回
`fallback_chain` 让人手动做，而是按阶梯自动往上走一层，并把每层留痕写进信封：

| 层 | 名称 | 默认 | 做什么 | 记账 |
|---|---|---|---|---|
| L0 | `anonymous` | 是 | 现有匿名链（适配器 + 六级传输链） | 匿名覆盖 |
| L1 | `anon_cookie` | 是 | GET 平台首页拿匿名 visitor cookie，再带 cookie 重放 | **仍算匿名覆盖** |
| L2 | `browser_profile` | 是 | 读**本机**浏览器已有会话（只读、解密后重放） | `authorized_session`，不计匿名覆盖 |
| L3 | `authorized` | 否（需 `--max-escalation 3`） | `awr auth set` 里用户自己的 cookie | `authorized_session` |
| L4 | `client_bridge` | 否 | 本机 wx_channels_download 桥（仅视频号） | `authorized_session` |
| L5 | `human` | — | `NEEDS_HUMAN`：写清在哪个页面点一下什么 | — |

| 字段 | 含义 |
|---|---|
| `escalation.enabled` | 阶梯是否开启（`--no-escalate` 关） |
| `escalation.max_level` | 本次允许的最高层（`--max-escalation {0,1,2,3}`，默认 2） |
| `escalation.levels_tried` | 实际走过的层，按序；`["anonymous"]` 表示只跑了 L0 |
| `escalation.won_at` | 哪一层把"不可读"变成"可读"；`null` = 全失败 |
| `escalation.attempts[]` | 每层一条：`level, ok, wall, reason, ms, sources_used, cookie_names_only`（**只记 cookie 名，绝不落值**） |
| `escalation.next` | 下一层的人工可执行动作；`level` 为 `authorized`（含 `awr auth set ...` 命令）/ `client_bridge` / `egress`（网络不通则换出口） |
| `escalation.reachable` | 升级前的可达性判定（DNS/TCP/TLS；`UNREACHABLE_*` 直接给出口建议，不读浏览器 cookie） |
| `access_mode` | 记账口径：`anonymous`（L0/L1）或 `authorized_session`（L2+） |
| `counts_as_anonymous` | 该次读取是否计入匿名覆盖（L2 起为 false） |
| `login_free` | `access_mode == "anonymous"` 时为 true |

`get-many` 每条 `results[]` 带自己的 `escalation`，顶层 `escalation` 是批次汇总：
`won_by_level`、`attempts_by_level`、`authorized_reads`、`counts_as_anonymous`、`next[]`。

## 判读顺序（agent）

1. `status` —— ok/empty/error 决定后续分支
2. `schema` —— 确认信封结构版本
3. `error.code`（若 error）—— 边界码 vs 系统错误
4. `result_count` + `items[]` —— 取数据
5. get 的正文走 `text_full_file`
6. `escalation.won_at` / `access_mode` —— 这次读到的内容是不是靠你自己的会话；
   若是（`authorized_session`），报数时**不能**算进匿名覆盖

此为有界公开样本接口，`complete` 恒为 false；不要把样本当全量。
