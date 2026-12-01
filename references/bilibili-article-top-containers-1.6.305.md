# B站专栏置顶容器合并（1.6.305）

`research_bilibili_article_wbi_tree.py` 原来用 `ids_of()` 把 `replies`、`top_replies`、`top`、`hots` 都计入根 ID，但随后只遍历 `replies` 行加入展开队列。若置顶根有子回复，就会漏掉。本版让所有四个容器里的行都进入根集合和展开队列。

文章 `51021310` 用站点签发的匿名访客会话复核：WBI 两种排序各一次 `code=0`，分页根 6 个，`top_replies` 有 1 个不在分页根里的根 `304364356545`，证明结构缺口真实存在。正文接口本轮返回 `-509`，失败回执保留，不用搜索摘要冒充正文。原始证据在 `assets/live-receipts-1.6.305/bilibili-article-top-containers-51021310/` 和 `assets/live-receipts-1.6.305/bilibili-article-top-probe/top-article-result.json`。

结果仍标 `complete=false`：当前匿名可见窗口和提示数会变化，置顶合并只修复容器遗漏，不证明整棵评论树完整。全程不登录、不读 Cookie 值/令牌/browser profile，不绕验证码、不轮换身份、不调用付费服务。
