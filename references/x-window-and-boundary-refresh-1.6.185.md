# X 状态扩窗与匿名边界复核（1.6.185）

此前 1.6.181 记录三个新 `from:` 句柄全部 429。本轮复核发现 `from:AnthropicAI` 已恢复，返回 HTTP 200 与 20 条 RSS 状态；`from:GoogleDeepMind`、`from:MetaAI`、`from:Qwen` 仍为 429。把 `from:AnthropicAI` 与 1.6.180 已验证的 `from:OpenAI` 合并，当前可复核唯一状态从 58 增至 **78**，新增 20 条；并集回执 SHA-256 `abc897caef8c7a494c133c9912e11df91489dd1c492bc1dc9a03831bd9f19884`。

同一轮另做五个入口的一次性边界探测：`x_nitter_anthropic` 为可解析 RSS；`x_nitter_google_deepmind` 429；微信公众号公开文章的评论 API 返回验证外壳，`commenttopic` 返回 404；FxTwitter 搜索返回 404 JSON。五个原始正文与 SHA-256 在 `assets/live-receipts-1.6.185/anonymous-boundary-refresh/`，其中微信验证正文 `068d9ab18cbfcf8b5ad8370acd5d98eb6fd79f050f01896f1bf1524a160c5134`。

结果仍是第三方镜像的有界窗口：每次约 20 条、没有分页游标扩展，429/验证/404 只记录接口边界，不推断内容不存在。全程不登录、不读 Cookie/令牌/profile、不绕验证码、不轮换身份、无自动重试；所有结果 `complete=false`。