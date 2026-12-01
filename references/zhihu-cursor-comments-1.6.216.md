# 知乎文章评论游标突破（1.6.216）

此前 `research_zhihu_article_comments.py` 只探测数字 `offset=10`，得到空页并把匿名窗口记为有界。1.6.216 发现公开接口在 `paging.next` 里返回服务端游标；按游标连续翻页后，同一篇文章的根评从 20 条提升到 181 条（提示总数 258），再按每条根评的子评游标读取 67 条子评。

适配器 `scripts/research_zhihu_article_cursor_comments.py` 对 `score` 和 `ts` 两种排序分别跟随 `paging.next`，按评论 id 去重；子评同样跟随游标。游标 URL 含站点生成的不透明值，适配器只在内存里使用，落盘前压缩成 URL SHA-256；原始响应字节只记录哈希，不保存可能带会话值的正文。全程不登录、不读 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份。

## 本次实测回执

- 适配器 SHA-256：`b4f74dfb3172cb12ddcd7bfc4d0c20293c684b1390ba76237feb83f2663b23e6`
- 结果：`assets/live-receipts-1.6.216/zhihu-article-cursor-comments/result.json`，SHA-256 `4662ec2cbafb00019991779085023ad85a7e4b798656a4bd4f832919ef0877db`
- 评论：`assets/live-receipts-1.6.216/zhihu-article-cursor-comments/comments.json`，SHA-256 `72f488d1c68eac1e77caedaa28efe78c61b3d14fd834aaa65e774ee56890178d`
- 根评游标探测：`assets/live-receipts-1.6.216/zhihu-article-cursor-probe.json`，SHA-256 `ac184c035dfda5a5f725e92948707ec80e3282df380bb62b0f3185d29f8b9ee3`
- 提示总数 258，实读根评 181，子评 67，合计 248 条节点；`complete=false`

## 问题评论的仍然受阻证据

一次性匿名浏览器打开 `https://www.zhihu.com/question/543841577` 后，页面上下文请求 `/api/v4/questions/543841577/comments` 与 `/api/v4/comment_v5/questions/543841577/root_comment` 都返回 HTTP 403，正文为 `need_login=true`、`code=40353`，并跳 `unhuman` 页面。原始浏览器回执：`assets/live-receipts-1.6.216/question-v5-browser-raw.json`，SHA-256 `7aa1733e1b5db85cec819468530d9823225c02374534721ac8676cc4d9a3ce92`。这说明问题评论的匿名窗口仍不可读，不能把文章游标的成功外推到问题评论。

## 边界

- 181/258 仍是匿名公开窗口；隐藏、删除和审核中的评论不在其中，结果固定 `complete=false`。
- 文章游标只在 `www.zhihu.com` 主机下有效；从 `zhuanlan.zhihu.com` 直接相对请求会 404。
- 已读子评按根评游标归并，仍不是平台内部全量树。
