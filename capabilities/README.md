# 按证据需求规划工具

从技能根目录运行，无需安装另一仓。命令只读本地目录、登记表和标准输入，不执行候选、不发请求、不写任务状态。先确认本轮模式和规则，再规划。把报告当作 `tool_plan` 的输入，不是 `ground`、真实回执或发布凭据。

```console
python capabilities/plan.py audit
python capabilities/plan.py list
python capabilities/plan.py show --path scripts/adapters/bilibili/research_bilibili_comments.py
python capabilities/plan.py plan --platform bilibili --object video --need roots danmaku --have url cid
python capabilities/plan.py plan --platform youtube --object video --need thread --have url
python capabilities/plan.py plan --platform weibo --object post --need sentiment --multiple --have url receipts-2 corpus
python capabilities/plan.py plan --platform generic --finding number --gap F2 --have pdf line-layout spec inputs
```

## 看懂本批和后续批次

`order` 是同一对象的需求依赖顺序，不是运行日志；`first` 是该项未来可能用的候选。**当前只看 `next_steps`**。同一输入的同一路径可同时覆盖多个需求，例如画面与音轨只安排一次媒体读取，回执仍分两项验收。如果上游缺输入、需复核、没有候选，后续不进入本批。`check` 接收累计记录，返回剩余 `next_steps` 和 `blocked_by`。`review_records` 列出已提供但未通过检查的记录，不能将它们排入自动重试。遇访问边界停止该路径。运行时人工卡可用 `--platform generic --need runtime-evaluation` 等查询，始终仅作查阅。

同一条计划只描述同一研究对象。系列步骤用一致的 `object_id`，子步骤 `input_receipts` 数组引用 `depends_on` 各项的回执。多窗口 `merge` 要有 `inputs` 份不同输入回执，不能把合并结果当输入；局部样本不允许被下游标成完整。完整分页将真实终止理由规范化为 `exhausted`、`end`、`no_more` 或 `last_page`；`timeout` 等不算已到末页。数据不足先补输入并重算计划，`--have` 本身不是回执。单独分析已有语料用 `--need sample --have corpus`；若指定多窗口，先检查合并步骤。

运行时事实：`runtime_facts` 反映本机解析到的工具，不是联网结果。`yt-dlp` 支持本仓经 SHA-256 校验的单文件、兼容虚拟环境、Termux、PATH 或隔离 Python 模块，不能用 `--have yt-dlp` 代替缺失依赖。先执行 `python -B setup_runtime.py --check`，需要版本检查时用 `python -B awr.py doctor`。

## 每轮动作

- 明确对象和目标范围。`--need` 可多选。`--have` 是已具备的**输入种类**，不是实际值、命令行参数、文件或网址。缺输入先运行不带 `--have` 的同一查询，查看 `missing` 和 `objects`。平台专用优于通用；有独立贡献的需求可以并行。`first` 是优先复核的候选，不是脚本运行许可。不同分支分别验收，同类满足后停止。
- `candidate` 是初选；`waiting_input` 先补输入；`manual_gap` 无合格映射，查看 `review_only` 后保留缺口；`recheck_required` 只有历史冲突或版本变化的候选，核验前不优先选。`history` 只作历史提示。旧 `live=true` 与 `CLI_HELP_ONLY` 冲突的 24 项降为 `conflict_help_only`，不改原始审计。早期帮助检查不等于上游结果。`audit` 字段为 `docs/adapter-audit/groups/<组名>.md` 中的标题行。
- `--multiple` 表示存在多个同对象的评论窗口，合并需兼容的上游输入；`segmented` 是元数据、分段和合并，只有 XML 不能交给分段合并器。`video` 分开检查原件画面和音轨；只查字幕用 `captions`。`paper` 单独查书目、全文、勘误。`finance` 中的 `independent` 是独立性人工核验项，没有核实就保留缺口，不拿同源转载顶替。
- `--finding` 接受 `number/time/source/sampling/media/alternative`，配合 `--gap` 写问题编号。按每个问题分别建计划，不能仅改措辞。比对实际新增原件、引用位置及新会话结论；脚本不代替独立审稿。
- `check` 与 `plan` 参数一致，从标准输入读取 JSON 数组，每个需求一条。示例仅展示字段：

```json
[{"need":"roots","kind":"roots","state":"observed","method":"public_read","script":"scripts/adapters/bilibili/research_bilibili_comments.py","object_id":"video-id","target_match":true,"source":"来源标识","locator":"窗口定位","receipt":"原始回执定位","scope":"公开首窗","count":2,"complete":false}]
```

`method` 为 `public_read` 或 `local_analysis`。完整样本要求 `has_more=false`、`stop_reason`；回复还要 `parent_linked`，视听需要 `timecode`，合并需 `inputs` 和 `dedup_key`，样本需 `denominator/dedup_key/limitations`，表格需 `page/column/unit`，数字需 `formula/input_locators/unit`。复核记录另需 `gap_id` 与 `new_evidence`。状态码 2 表示有缺口或输入不合法；字段完整仍不证明真实性，`partial` 不得外推全量。没有已有证据时不得自行填表宣称成功。登录墙等访问边界停止并留记录。

## 生命周期与维护

`candidate` 进入选型池；`manual` 只能查卡；`support` 由父模块加载；`internal` 由控制流程管理；`maintenance` 仅维护请求触发；`diagnostic` 仅诊断；`review` 只作边界登记，不自动调度。没有独立主入口不等于无用。脚本与需求的关联是离线审核结论，不是实时可用性。角色不同不能用同一调用率指标。

`audit` 核对 `scripts/`、根目录入口、`agent_wholly_reach/`、`capabilities/` 的 Python、MJS、CJS、JS、PS1、SH 代码。第三方依赖、资产、测试、缓存不计业务脚本。新增、缺失、重复、换行归一后内容变化、无角色或空合同均报错。仅已登记且非候选的既有本地内容例外会显式报告；不自动接受新差异。`registry.json` 为随仓的独立快照，更新前核对原始记录、用途、版本、输入和反例，不按文件名自动晋升。不要刷新哈希来掩盖失败。执行 `python -B -m pytest -q -p no:cacheprovider tests/test_capability_plan.py` 离线回归。规划器不是主工作台硬门，未接入的调用不会被拦截。

```console
python capabilities/plan.py explain --platform bilibili --object video --need roots danmaku --have url cid --path scripts/adapters/bilibili/research_bilibili_comments.py
```
