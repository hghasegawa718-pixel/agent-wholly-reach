# 微信公众号评论匿名边界（1.6.152）

此前只记录了 `no session`，没有证明参数是否齐全。本轮从一篇公开文章的 HTML 中提取真实 `__biz`、`appmsgid`、`idx` 与 `comment_id`，再用五种普通参数组合访问第一方 `appmsg_comment` 接口，全部返回 `no session`。这不是参数缺失造成的失败。

## 路线

`scripts/research_wechat_comment_boundary.py --url <公开文章URL> --output-dir <目录> [--proxy host:port]`

1. 匿名读取公开文章页，提取 `var biz`、`var appmsgid`、`var idx` 和 `comment_id`；页面里的 `preload_comment_list` 是空字符串。
2. 以同一文章页作 Referer，依次请求 `mp.weixin.qq.com/mp/appmsg_comment?action=getcomment`，覆盖带/不带 `comment_id`、`scene=1`、`mid` 替代 `appmsgid`、不带 `offset` 等形状。

## 线上回执

回执目录：`assets/live-receipts-1.6.152/wechat-comment-boundary/`

- 文章：`https://mp.weixin.qq.com/s/hz9JXtJeUPRfUGzfD-pZuA`
- 文章 HTML HTTP 200、4,931,048 字节、SHA-256 `9aaad4c1b63b125355d8dac51263c490f0ce662fee048be6b0a5e93f4670ef19`。
- 提取到公开标识：`biz=Mzg5Mjc3MjA5Nw==`、`appmsgid=2247495239`、`idx=1`、`comment_id=4520446507472535553`，`preload_comment_list_present=true` 但列表为空。
- 五个评论请求均 HTTP 200、111 字节，`errmsg=no session`；首个响应 SHA-256 `fd43e8b35d199bc7a4435a9a05fdbde0e399fcafbe89405c3fc09952973158f3`。
- 结果 `available=false`、`complete=false`，共 6 次请求。

## 边界

- 文章 HTML 与评论响应只计算 SHA-256，不写盘；站点签发值不进入交付包。
- 没有登录、Cookie、令牌、浏览器 profile 或验证码绕过；不把公众号评论写成可读内容。
- 已知 URL 的文章正文与公开搜索索引标题/摘要仍由原适配器覆盖，这条边界只针对评论。
