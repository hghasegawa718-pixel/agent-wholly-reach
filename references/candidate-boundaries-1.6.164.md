# 新候选工具边界（1.6.164）

固定代理 `http://127.0.0.1:7890`、不登录、不读用户 Cookie/令牌/profile、不绕验证码、不轮换身份。本轮对四个新候选做接口级实测，原始 README、抓取 JSON 与汇总回执保存在 `assets/candidate-boundaries-1.6.164/`，汇总回执 SHA-256 `e0b4b52d84da54d0b5688788334a294a04f54f1d3a3ab32baff0235bb38834e9`。

- **ToolzerHub TikTok 抓取器（MIT）**：`comments 7304809083817774382 --limit 5000` 读到 2419 条，与既有 TikTok 匿名直连通窗的 2419 条按 cid 完全重合，新增 0，提示 2750。它继续越过 `has_more=false` 直到连续三个空页，仍没有突破匿名窗口。原始评论 SHA-256 `a9d64d8bf57771a5497f2d56c287ca11b924db5575531753e17af2efa602566a`。
- **知乎 scraper MCP**：README 明确要求 `zhihu auth paste` 导入浏览器复制的登录 cURL，凭据在 `~/.zhihu-cli/`。这与匿名约束冲突，不安装、不导入登录态。
- **抖音评论筛查工具**：README 要求扫码登录并把抖音 Cookie 保存在本地浏览器配置目录；代码捕获 `comment/list`，没有子评论路由。不采用。
- **小红书热门笔记工具**：Apify actor，按每千条笔记 3 美元计费且需要 `APIFY_TOKEN`。可继续作为 licensed 候选，但没有匿名免费能力，本轮不调用。

这些是边界证据，不是覆盖提升；相关平台仍保持原有 `complete=false` 的有界样本。
