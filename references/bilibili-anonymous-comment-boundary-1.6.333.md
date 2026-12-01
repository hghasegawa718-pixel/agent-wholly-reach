# B站主视频评论匿名边界（1.6.333）

视频 `av117629809328977` 的公开提示为 434 条。四种根排序（0/1/2/3）各返回同一组 188 个根评论；根游标 `is_end=true`。每个有回复的根同时用 floor 与 page 两种游标读取，得到 238 个子评论；根页内嵌的 92 条回复全部落在这 238 条里，没有新增。旧版匿名评论接口只返回 3 个根且没有新 ID；详情接口没有折叠 ID；所有根行的 `folder`、`invisible`、`state` 都没有隐藏标记。

可枚举的匿名公开节点是 188 + 238 = 426，提示 434 与它的差额 8 无法用现有匿名接口解释。这里记录的是**接口级边界**，不是完整覆盖：`complete=false`，`boundary_confirmed=true`。删除、隐藏或登录后可见的行不在匿名窗口内。

回执：`assets/live-receipts-1.6.333/bilibili-anonymous-comment-boundary-1734/`，SHA-256 见同目录 `manifest.json`。
