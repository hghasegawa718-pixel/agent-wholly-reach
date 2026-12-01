# 1.6.318 知乎问题页到回答评论的匿名语料扩展

此前知乎问题页只能从 `#js-initialData` 读到嵌入的热评（本例 2 条），问题评论接口仍返回 `need_login`。本版利用热评条目的 `embedded_at` 路径所暴露的回答 ID，继续读取这些回答的公开评论与子回复；问题页 HTML 与回答评论接口都是匿名公开入口，没有登录、Cookie、令牌、浏览器 profile、验证码处理或身份轮换。

## 路线

`scripts/research_zhihu_question_answer_corpus.py --url <公开问题URL> --output-dir <目录> [--proxy host:port]`

1. 复用 `research_zhihu_question_hot_comments.py` 在全新匿名浏览器上下文读取问题页 SSR，保留热评结果与初始数据 SHA-256。
2. 从 `root.initialState.entities.answers.<id>.hotComment` 抽取回答 ID，去重并限量。
3. 对每个回答读取 `api/v4/answers/<id>/comments` 的 `score` 与 `normal` 两种公开排序，按 `paging.next` 翻页；再对根评论读取 `comment_v5/comment/<id>/child_comment`。
4. 以评论 ID 去重，写入 `comments.json`、`requests.json` 和 `result.json`。原始响应体只计算 SHA-256，不落盘；站点签发的 session、redirect、重定向 URL 均不写入。

## 线上实测

- 问题：`https://www.zhihu.com/question/2014397594542040051`
- 回执：`assets/live-receipts-1.6.318/zhihu-question-answer-corpus/result.json`（下方为实际路径与哈希）
- 实际路径：`assets/live-receipts-1.6.318/zhihu-question-answer-corpus/result.json`
- SHA-256：`2bbadcca49eb6b7d38c15588fc32ff4fc558770f22dec893270119c57ab3b60e`
- 问题页标签 64 条评论，SSR 热评 2 条；暴露 2 个回答 ID。
- 匿名接口读数：140 次请求，478 根 + 162 子 = 640 条唯一评论；某回答提示 1128 条，本窗口读到 562 条。
- 对照：不带热评嵌入的新问题 1908480548659225029 在同样匿名 SSR 下没有 initialData，回答评论接口仍 403 `need_login`，因此本路线只适用于 SSR 暴露回答 ID 的问题。

## 边界

- 这是问题级匿名可读语料的扩展，仍是有界样本，`complete=false`；提示总数不是覆盖数。
- 回答 ID 只来自 SSR 热评；没有热评嵌入的问题、圈子、盐选和受保护内容不在范围内。
- 同一回答的两种排序按 ID 合并，重复评论只计一次；隐藏、删除与审核中评论不做推断。
- 不登录、不读取 Cookie/令牌/profile、不绕验证码、不轮换身份，遇到站点限制即停止并记录。
