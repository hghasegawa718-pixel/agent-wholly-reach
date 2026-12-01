# 本次研究的可选社区来源

每次开始新的研究时，初始化新的 runtime；同一问题再次调用也属于新 run。初始化生成 `run_id`、精确问题文本的 `question_sha256`、随机 `prompt_id` 和 `pending` 状态。只在明确继续原研究时恢复原数据库，不能借“恢复”沿用另一轮研究的同意。

在每轮研究入口使用宿主原生提问工具询问：“这轮研究启用哪些社交平台搜索？”提供四个选项：**仅国内、仅国外、两者都启用、两者都不启用**。这是每轮研究开始时的选择，后续关键词改写和补查沿用该轮选择，不逐工具调用重复询问。

- 国内社交平台：抖音、小红书、贴吧、哔哩哔哩、微博。
- 国外社交平台：X、YouTube、TikTok、Tumblr、Instagram、Facebook、Reddit。

1.6.373 起 CLI 新建研究默认使用 [常驻强制 28 源](mandatory-28-sources-1.6.373.md)，v3 consent 自动选中原 12 平台与 16 个新增来源；旧四选一仅可通过 `--legacy-community-selection` 使用。

选择后可读取 [1.4.0 平台实测状态](../assets/social-platform-health-1.4.0.json)，先看当前已验证的读取接口、登录状态和已知限制。该文件是固定日期的证据快照，不代替当前用户选择、实时访问或当轮来源核验。每条新突破另记在 [1.4.0 突破清单](platform-breakthroughs-1.4.0.md)。

问题描述说明来源用于补充公开观点；需要登录时由用户在正常浏览器中操作。读取 `community-status` 后，把真实用户选择连同三个绑定字段写回。异步提问已发送而用户尚未作答时保持 `pending`；关闭、取消或用户明确稍后决定可记为 `unanswered`。普通研究继续，不把超时、已有登录或上一轮同意当作本轮同意。宿主提问能力不可用时，使用本地工作台或当前对话中的同一四选一问答，不假称已显示原生弹窗。

`accepted` 只覆盖选定平台；未选的平台仍关闭。`pending`、`declined`、`unanswered` 均不进行定向社区搜索、平台访问或使用其社区内容作补充证据，但不阻塞普通来源检索、读取、核验和交付。通用搜索可能偶然返回社区链接；这不授权打开、追踪或引用这些社区观点。用户稍后主动选择时先执行 `community-reprompt`，获得新提示标识，再记录明确回答。重新询问立即撤销旧选择；旧响应和重复提交都被拒绝。不得自动反复追问以迫使用户同意。

## 同意后的平台覆盖

把每个当前选定平台加入本轮覆盖表，按研究主题**实际执行**定向关键词搜索或站内检索，再选择真正相关的原帖、视频和可见评论阅读。选择意味着必须检索，不能以新闻已足够、该站可能低价值、接口尚未连接、只有计划或列表为由自行跳过。分平台调用，批次可并行；这属于有范围的跨平台调查，不承诺穷举整站，也不凭空设最少来源数。关键词、调用时间、工具及参数、真实返回、排序、候选相关性、原帖和评论读取范围分别留存。元数据、接口目录、本地旧语料和 `planned_not_executed` 都不算实际平台搜索；搜索摘要不升级成原帖正文。普通搜索偶然出现的社区链接，在本轮同意之前只作为未访问候选。

无相关结果只能表述为本次实际查询的观察，保留返回候选及相关性判断；检索受限不等于没有讨论。遇真实登录、验证码、robots、安全或访问限制时按下节停止相应路径，记录已执行动作与返回状态；正常获准路线仍可执行则继续，其它平台继续。预算或外部限制导致未搜/未读时明确列为未覆盖并交付 `partial`，不将预算说明当作搜索已完成，也不把计划补查计为已执行。

登录墙出现时记录接手状态，向用户给出明确的平台和正常登录页；其它已授权平台及原始来源继续。最终文章说明社区覆盖及其对结论的实际影响，未覆盖平台留在遗漏中，不用“已遍历所有平台”替代记录。社区之间的搬运和同源转述只算一个来源家族。

## 逐平台实际覆盖核验

交付前保存 `community-coverage.json`，运行本地只读检查器；格式、实际调用记录与示例见 [平台接入路线的覆盖回执](community-connectors.md#覆盖回执与本地检查)。它从 runtime 的**当前有效选择**取得必需平台，不扩大旧同意或要求已撤回平台。每站记录实际搜索、相关原帖、原帖所属可见评论以及登录/安全限制；不把接口已列出当已调用，不把元数据当正文，也不把评论样本当全部评论。

```powershell
python -X utf8 scripts/research_community_coverage.py --db <本轮数据库> --coverage <community-coverage.json>
```

`mechanical_pass` 只表示记录与原始返回字节绑定、状态和缺口相容；`coverage_complete` 与各站 `search_attempted/search_returned/original_read/comments_checked` 另看。真实受限并说明缺口可通过记录核验而保持 `partial`；没有实际调用与限制回执的漏搜不能通过。一次关键词为空但另有实际打开的已知原帖元数据、原文、可读评论，或与实际原调用绑定的已知来源受限回执时，分开保存空查询与已知来源，可如实 `partial`，不被迫把整个平台写成无相关结果；元数据和受限观察仍无原文阅读信用。混合查询仅在[覆盖回执](community-connectors.md#覆盖回执与本地检查)所列严格格式中可记明确受限的实际关键词尝试，始终不给独立搜索结果或原帖信用；无法核验时保留附录，不为补格式重发受限请求。`--require-complete` 在诚实部分覆盖时返回退出码 2，记录错误返回 1。无代码环境时人工核验相同项目，不虚构脚本通过。工具来源真实性、相关性、证据质量和研究充分性仍须研究者核对。

## 状态与调用

新运行的 `community` schema 为 `research-community-consent-v2`，`scope_version=2`，状态仍为 `pending | accepted | declined | unanswered`。`group_choice` 保存真实分组选项，`selected_platforms` 保存展开后的稳定平台 ID。

新入口使用 `--choice domestic | international | both | neither`，依次映射为国内五项、国外七项、十二项全部、空选择。`neither` 的状态为 `declined`；没有答复不代填它。旧 `accepted/declined/unanswered` API 为兼容已有宿主保留，显式平台子集只能在本提示实际提供的平台内选择。

旧七平台 v1 记录保持原 `run_id`、`prompt_id`、所提供七项、实际选择和访问状态。模块升级不扩张旧同意范围。需要加入新增平台时，用户明确重新选择：执行 `community-reprompt` 生成 v2 新提示，撤销未来派发使用旧选择的权限，并将旧提示/答案保留在 `community_history`；随后把新真实答复写回。历史工具回执不改写。

```powershell
python -X utf8 scripts/research_runtime.py --db <本轮数据库> community-status
python -X utf8 scripts/research_runtime.py --db <本轮数据库> community-answer --run-id <run_id> --question-sha256 <question_sha256> --prompt-id <prompt_id> --choice both --answer-source host_prompt
python -X utf8 scripts/research_runtime.py --db <本轮数据库> community-answer --run-id <run_id> --question-sha256 <question_sha256> --prompt-id <prompt_id> --choice neither --answer-source host_prompt
python -X utf8 scripts/research_runtime.py --db <本轮数据库> community-reprompt --run-id <run_id> --question-sha256 <question_sha256>
```

Python API：`Runtime.community_status()`；`community_answer(run_id, question_sha256, prompt_id, choice, platforms=None, answer_source='host_prompt')`；`community_reprompt(run_id, question_sha256)`；`community_access(run_id, question_sha256, prompt_id, platform, status)`。回答来源只允许 `host_prompt | local_dashboard | cli`，它记录传入渠道，不认证用户身份，也不自行弹出宿主窗口。只有真实用户回答可以写为 `accepted`，脚本不能替用户作答。

`ready()` 和 `begin()` 在同一持久化事务中重新核验当前选择；已排队的社区动作不能绕过后来的撤销或重新询问。URL、短链、域名筛选、`site:` 查询、常用平台名称和显式 `community_platforms` 都参与匹配。目标限于受控执行器中声明的动作；这不是任意浏览器、外部工具或重定向的网络拦截器。通用搜索结果、动态跳转、新出现的别名、语义含混的查询需要研究者判断。对只有不透明 provider 引用 ID 的后续 `open/find/click/screenshot`，必须把已知平台写入动作顶层 `community_platforms: ['youtube']` 等；未声明的平台无法由不透明引用自动识别。因此每次实际访问前仍需检查工具可见的最终目标，不能用不透明引用或跳转逃避选择。

受控执行器只允许 `web` 能力中的结构化只读操作：`search_query`、`image_query`、`open`、`find`、`click`（读取式链接导航）、`screenshot`；动作 kind 可为 `web_run` 或既有语义标签 `search/read/extract/verify`，其 payload 都必须满足同一只读字段约束，宿主适配器也必须实际映射到对应的只读工具。通过普通用户浏览器阅读时，也必须遵守同一轮选择。用户同意浏览不授权发布、点赞、评论、私信、关注或其它社交写入，不授权凭据提取、安全机制规避或任意代码执行。

社区动作的 `payload.search_query` 必须是数组，不是单个字符串；`enqueue` 失败时先运行 `action-schema --kind community_search` 读取模板，不要连续猜 `query`、`url` 等字段：

```json
{"id":"A010","gap":"Q1","kind":"community_search","capability":"web","strategy":"xhs-topic-zh","priority":1,"payload":{"search_query":[{"q":"主题 关键词","domains":["xiaohongshu.com"]}]},"community_platforms":["xiaohongshu"]}
```

## 登录与访问受限

只有本轮已同意的平台可以申请登录交接。遇到登录墙、验证码、访问限制时停止当前平台读取；保留已收到的失败/限制结果，记录固定访问状态，并把正常浏览器交给用户登录或完成人机验证。不要收集、复制或持久化密码、验证码、Cookie、会话令牌、浏览器配置或账号密钥；不要提取用户现有登录材料，不切换身份或绕过限制。研究数据库只保留状态和观察时间。

```powershell
python -X utf8 scripts/research_runtime.py --db <本轮数据库> community-access --run-id <run_id> --question-sha256 <question_sha256> --prompt-id <prompt_id> --platform youtube --status login_required
```

状态为 `login_required | captcha | unavailable | user_ready | not_needed`。前两项提示需要用户正常交接，`unavailable` 表示改用其它已授权来源；这三项会阻止执行器继续该平台动作，其它来源继续。用户表示已完成登录时记录 `user_ready`；确认公开页面无须登录可记录 `not_needed`。这些字段不证明已经认证，`authentication_verified` 始终为 `false`。恢复后重新检查页面实际可读性；仍受限就保持限制，不自动重试或绕过。对在途动作仍按原 action/token 保存实际回执；不能把登录失败当作允许重放。

## 社区证据的使用

社区内容用于记录经验、争议、反馈和待核实线索。保留作者公开身份/账号显示名、原帖或视频地址、发表日期（无法确认写 `unknown`）、观察日期、平台、检索/排序方式与样本偏差。说明推荐排序、自我选择、删帖、创作者激励、地区和语言范围等实际限制。不要把点赞量、热度、几条评论或搜索排名推断成总体比例，也不要把社区陈述升级为科学事实；涉及事实、技术结论或高风险判断时追溯原始材料并用适当权威证据核验。

同一原帖、转载、剪辑、搬运、嵌入以及新闻转述属于同一来源家族；逐条核对原始出处并共用 `origin_family`，不能按平台数或转载数重复计作独立证据。无法确定原始出处时明确保留限制。脚本验证家族字段一致，不能自动判断两个帖子是否独立。

社区动作产生的 `note` 必须提供 `--community-source <JSON文件>`，并使 `--family` 等于 `origin_family`。通用搜索中发现的社区内容也需要同样的来源标记和本轮同意。字段如下（字段均为非空字符串，日期不明要明确写出）：

```json
{
  "platform": "youtube",
  "source_url": "https://www.youtube.com/watch?v=PUBLIC_VIDEO_ID",
  "source_identity": "公开频道名 / 视频标题",
  "published_at": "unknown",
  "observed_at": "2026-11-03T00:00:00Z",
  "retrieval_order": "相关性排序，结果第 1 项；评论按热门排序",
  "sample_bias": "推荐与自我选择样本；不能估计总体比例；仅代表可见作者陈述",
  "origin_family": "original-post-001"
}
```

只保留公开规范链接，移除追踪和登录参数；允许 YouTube 的公开 `v/list/t` 标识和哔哩哔哩分 P 的 `p` 参数。`note` 强制保存 `evidence_type: community_opinion`、`scientific_fact: false`，并把来源字段纳入外部审查绑定。这是来源类别与审查线索，不是自动完成可信度、独立性或内容真实性判定。

## 文档站的原始端点

只取得标题或空壳时，先确认页面框架，再读取同站公开原始文本：VitePress 可尝试页面路径加 `.md`、`index.md` 和 `.vitepress/config.*` 中的 `srcDir`/侧栏路由；Docusaurus 可尝试页面路径加 `.md`、`sidebars.*`、`docusaurus.config.*`；MkDocs 可依据 `mkdocs.yml` 的 `docs_dir` 和 `nav` 找 `.md`。这些是检索技巧，实际 URL、版本和正文仍须核对，不把框架配置当成目标文章内容。
