# 1.6.280 Instagram GraphQL/Jina 并集修正

此前 Instagram 评论并集适配器只按 `pk` 统计匿名 GraphQL ID；当前公开 GraphQL 结果使用 `id`，导致 2475 条节点在摘要里显示 `anon_unique=0`。本版修正计数，并新增 `scripts/research_instagram_graphql_union_input.py` 把 GraphQL 结果规范化成并集适配器输入。

对公开帖子 `DfajF1zvsbl` 实测：匿名 GraphQL 2475 条、igwatcher 302 条、Jina 8 条，重叠 274，Jina 独有 0，并集 **2503** 节点。回执：`assets/live-receipts-1.6.280/ig-union-dfaj-1123/instagram-union-result.json`，SHA-256 `5cd58c1f7481453e53bcd3037a35c35a4a5b5613df6409c768295e49908be84d`。

这修正了摘要统计错误，但没有把有界样本写成全量树；子回复 REST 仍跳登录，结果保持 `complete=false`。未登录、未读取 Cookie/令牌/profile、未绕验证码、未轮换身份。
