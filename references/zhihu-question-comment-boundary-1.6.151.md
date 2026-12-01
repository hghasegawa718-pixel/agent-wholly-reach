# 知乎问题评论匿名边界（1.6.151）

文章评论在 1.6.150 通过「省略 offset + 正确 Referer」拿到真实正文后，同样形状被用于问题评论复核。五次匿名 GET 全部 HTTP 403，返回 `need_login` 跳转 JSON；这与旧端点在缺少正常请求头时的失败不同，说明问题评论目前没有与文章评论相同的匿名窗口。

## 路线

`scripts/research_zhihu_question_comment_boundary.py --url <公开问题URL或ID> --output-dir <目录> [--proxy host:port]`

1. `comment_v5/questions/<id>/root_comment`，分别按 `score`、`ts`、`created` 排序，省略 offset。
2. 旧版 `/api/v4/questions/<id>/comments?...status=open`。
3. 用问题 ID 误作 answer ID 的 `comment_v5/answers/<id>/root_comment` 对照。

全部带 `Referer: https://www.zhihu.com/question/<id>`、`x-requested-with: XMLHttpRequest` 和普通 Chrome UA。

## 线上回执

回执目录：`assets/live-receipts-1.6.151/zhihu-question-comment-boundary/`

- 问题：`https://www.zhihu.com/question/543841577`
- 五次请求全部 HTTP 403、243 字节，原始 SHA-256 都是 `9ef934982e4d5b765821273bb907d4189aec1f54dc7ff156f68bcc64f8078105`。
- 403 JSON 中的 `session` 跳转值属于站点签发状态，**不写入回执或交付包**；这里只留状态、字节数、SHA-256。
- 结果 `available=false`、`complete=false`，没有自动重试或身份轮换。

## 边界

- 问题评论与文章评论、回答评论分别判断；文章评论可用不能外推到问题。
- 本轮没有读取登录态，也不绕 `unhuman` 验证。若平台政策或匿名窗口改变，应重新跑这个适配器取新回执，而不是改写本轮结论。
