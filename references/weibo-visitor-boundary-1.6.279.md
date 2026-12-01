# 1.6.279 微博匿名访客 cookie 边界

此前微博深层评论在公开窗口后返回 `ok=-100 NEED_LOGIN`，但尚未排除「站点签发的匿名访客会话」这条路线。本版新增 `scripts/research_weibo_visitor_boundary.py`：通过公开 passport 接口在内存中生成访客 cookie，只记录 cookie 名称和响应哈希，不保存任何 cookie 值；随后用同一会话读取首屏和续页。

回执：`assets/live-receipts-1.6.279/weibo-visitor-boundary-1123/weibo-visitor-boundary-result.json`，SHA-256 `8bcdf401acb00139a5dfbfdd75c4c5859dbab99aab73aae032ab99e46f76d1c1`。

- 访客会话成功建立，cookie 名称 `SRF/SRT/SUB/SUBP/SVB`，值未落盘。
- `m.weibo.cn/comments/hotflow` 首屏读到 20 条真实根评并返回 `max_id`。
- 同一 `max_id` 以 `max_id_type=0/1` 续页均返回 `ok=-100`、0 条。
- `weibo.com/ajax/statuses/buildComments` 续页返回 `ok=0`、0 条。

结论：站点匿名访客 cookie 不能突破深层评论窗口；此前 1.1 万根评级别的公开窗口仍是匿名边界。结果 `complete=false`，不登录、不读取用户 Cookie、不绕验证码、不轮换身份或出口。
