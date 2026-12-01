# 公众号留言回复汇总：公开的读者留言与回复正文（1.6.265）

评论接口本身仍匿名关闭，见 [wechat-comment-cache-boundary-1.6.263](wechat-comment-cache-boundary-1.6.263.md)。本页记录的是另一条真实可用的匿名路线：部分公众号把读者留言和作者回复整理成普通公开文章，正文里逐条写着“问/答”。这类文章可由公开索引定位并按正文读取，不属于评论接口，也不是完整评论树。

## 适配器

`scripts/research_wechat_message_digest.py`：

- 默认查询 `公众号 文章 留言 回复汇总`，复用 Sogou 微信公开索引与 Baidu 规范链接解析，读取 `mp.weixin.qq.com` 公开正文；
- 解析编号 `1、问：… 答：…` 块，输出 `question`、`answer`、`source_title`、`source_url`、`article_sha256`；
- `--from-index <已保存的 research_wechat_index_body 结果>` 可以直接解析既有回执，不再发新请求。百度触发安全验证时用这个模式，不绕验证码；
- 不读用户 Cookie、令牌或浏览器 profile，结果 `complete=false`。

## 本轮实测

先做三组公开索引取样，主题分别是“公众号 留言 截图”“微信文章 评论 截图”“公众号 精选留言 展示”。第三组解析出 10 篇文章，其中 7 篇是留言回复汇总。用 `--from-index` 解析这 7 篇正文，得到 **484 条读者提问与作者回复**，例如“老师黄豆和萝卜都要吃掉吗 / 吃掉更好哦——小编”。

这证明的是：对**主动公开汇总留言的账号**，可以匿名拿到留言与回复的正文。它不证明任意文章的评论区可读，也不证明这些汇总覆盖了该账号的全部留言；作者的选择本身就是公开内容的一部分。

## 顺序

1. `python scripts/research_wechat_index_body.py --query '公众号 精选留言 展示' --output-dir <dir> ...`
2. `python scripts/research_wechat_message_digest.py --from-index <dir>/wechat-index-body-result.json --output-dir <out>`
3. 需要文章内图片时再跑 `research_media_discovery_enforce.py` 并逐张 `view_image`。

## 回执

- `assets/live-receipts-1.6.265/wechat-message-digest-1665/wechat-message-digest-result.json`
- SHA-256 `e295e97aa0a8e7195df73cd4e5bde53f0884c31cfee3238b7c3b791e63dbf0f6`
- 7 篇文章、484 条问答、`complete=false`。
