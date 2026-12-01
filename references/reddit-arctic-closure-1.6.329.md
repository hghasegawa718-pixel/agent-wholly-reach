# Reddit Arctic Shift 归档匿名闭合（1.6.329）

适用帖子 `r/ArtificialInteligence/comments/1khbx7l`。适配器用 Arctic Shift 公开 `/api/comments/search` 的时间窗口，从升序和降序两个方向读取并去重；不登录、不读 Cookie/令牌/浏览器 profile，不绕验证码，不轮换身份。

## 实测结果

- 6 个窗口全部 HTTP 200、无错误，读到 170 行、42 条唯一评论；升序和降序都因 `stagnant` 停止。
- 站点公开 `num_comments=40`，唯一评论数达到并超过该提示；适配器输出 `complete=true`，并记录 `complete_basis`。
- 这是公开归档快照的匿名闭合，不代表实时 Reddit 评论树；删除的评论和归档未收录内容仍在范围外。

## 回执

- `assets/live-receipts-1.6.329/reddit-arctic-closure/closure.json` SHA-256 `5d2330a0e513cd3b7752b4311a37a66ae09710a628c331de7a6a208747df5a6c`
