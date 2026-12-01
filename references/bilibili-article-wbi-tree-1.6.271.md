# 1.6.271 B站专栏 WBI 评论树

旧专栏适配器只请求 `x/v2/reply/main`，在高评论文章上会返回 0 条或很少几根；`x/article/view` 不带站点参数时还可能返回 -509。本版新增 `scripts/research_bilibili_article_wbi_tree.py`：正文请求补 `web_location=1315875`，评论改用 WBI 签名的根游标并合并 `mode=2/3`，子回复走公开 `/x/v2/reply/reply`。两类请求使用站点当前接受的公开客户端标识，不登录、不读 Cookie/令牌/profile。

## 线上结果

- 文章 `7860869`：回执 `assets/live-receipts-1.6.271/bilibili-article-wbi-tree-7860869/bilibili-article-wbi-tree-result.json`，SHA-256 `569c61ec707da0f36e5031dbe408106cbbc7e9f203ae7ab084dc9e2acba8ed15`。正文可读；43 根 + 30 回复 = **73/73** 节点，与接口提示数一致。
- 文章 `16246385`：回执 `assets/live-receipts-1.6.271/bilibili-article-wbi-tree-16246385/bilibili-article-wbi-tree-result.json`，SHA-256 `a6610d7d0504e2d6ac41eb95cb62a459e6ca95d3d5c20a012024f5b8dee9cdd0`。正文可读；37 根 + 33 回复 = **70/70** 节点。
- 文章 `51021310` 的正文接口本轮持续返回 -509，没有伪装正文；同一文章的公开 WBI 评论树读取到 40 根 + 117 回复 = 157 节点，提示 161。回执 `assets/live-receipts-1.6.271/bilibili-article-wbi-typed-51021310/bilibili-wbi-typed-result.json`，SHA-256 `aafe61b93b50a11cb11eb6c69c8569f579966d6efb44add1a322557ca8281def`。

## 边界

提示数只是线索，结果仍标 `complete=false`；隐藏/删除评论和更深层回复链没有证明。正文 -509 的文章保留失败回执，不用搜索摘要冒充原文。子回复接口偶发 -352 时会如实记录，脚本不做自动重试、不换身份、不绕验证。
