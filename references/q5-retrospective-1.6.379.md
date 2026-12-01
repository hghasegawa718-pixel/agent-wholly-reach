# 1.6.379 Q5 复盘：指定平台优先与视频号边界

Q5 题干只写“微信视频号上赵本山演唱《慌啥子嘛》的评论”，但任务初始化沿用了常驻 28 源同意状态，先执行了全平台搜索。用户纠正后，本题证据收敛为视频号入口发现、公开预览脚本、Scrapling 全方法关卡和公开报道对视频号评论的转述；28 源误跑回执只作过程记录。

插件修正：`research_runtime.py init` 在题目只点名一个平台时写入 `question_scope`，字段包含 `platforms` 与 `skipped_by_question_scope`；`enqueue` 对范围外平台动作直接报错。常驻 28 源同意状态保持不变，避免破坏现有 consent 校验，但不再因单平台题目自动执行。含“所有平台/各平台/全平台/不限于/综合/所有已知”或多平台并列时，不启用单平台收敛。

视频号证据边界：Baidu、360、Google、DuckDuckGo、Bing 和搜狗微信公开索引可确认“刘老根传媒”在 11 月 13 日发布及评论转述广泛存在，但没有找到目标视频 sph 短链。微信视频号 web 搜索路由返回 `Cannot GET`；公开预览页把评论交给 `WeixinJSBridge.openFinderView`。Scrapling 78 项方法关卡 `gate_passed=true`，评论列表请求仍不存在。公开报道中的引句是转述，不是原生评论列表；结果为 `boundary_confirmed=true`、`complete=false`。

Qwen 原生网页路线本次仍返回 `adapter_stopped`，常驻自写授权已登记，成稿标注“执行器自写，非 Qwen”。
