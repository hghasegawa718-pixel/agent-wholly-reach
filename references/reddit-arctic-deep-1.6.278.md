# 1.6.278 Reddit Arctic Shift 时间窗扩展

此前 Reddit 帖子 `1y10ss6` 的 Arctic Shift 匿名时间窗读到 2574 条唯一评论，提示 3961。本轮把每方向页预算从 30 提到 80，并显式关闭自动重试，重新走公开归档时间窗：29 页、2700 行窗口、2475 条窗口内唯一评论；与旧回执按评论 ID 合并后新增 **998** 条，并集达到 **3572** 条。

回执：`assets/live-receipts-1.6.278/reddit-arctic-1y10ss6-deep-1123/reddit-arctic-window-result.json`，SHA-256 `24d7f18119683ab84cfb5aeb31e21fdc6fa227537e79b5cfdf65d54129e8cbfd`。两个方向的停止原因都是 `empty_batch`，`automatic_retries=0`。

这仍不是实时全量树：Arctic Shift 是公开归档快照，提示数只是线索，隐藏、删除和登录可见评论不在范围内。不登录、不读取 Cookie/令牌/profile、不解验证码、不轮换身份或出口。
