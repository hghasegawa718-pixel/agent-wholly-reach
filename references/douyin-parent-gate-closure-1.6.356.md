# 1.6.356 抖音公开回复树关卡闭合

视频 `7387714210857372940` 的父评论 `7397955477126087459` 在正式全方法关卡后完成两层公开回复树闭合。

`research_scrapling_gate.py` 在 `https://www.douyin.com/video/7387714210857372940` 跑满 26 方法：`gate_passed=true`、`missing_methods=[]`，页面 853,701 字节可直接匿名取得。随后 `research_douyin_reply_tree_sfkj.py` 用公开免密钥签名服务实时读取该父评论：根回复提示 3 条、实际 3 条、`has_more=0`；对 3 个子回复逐一探测，下一层全部提示 0、返回 0、`has_more=0`，因此 `complete=true`，树节点 3。

另一个父评论 `7394102147736355621` 的公开窗口返回 0 条根回复，本项不把它写成闭合树，只作为空窗口记录。

视频本体沿用 1.6.327 已实际下载并逐帧/音轨/转写读取的回执 `assets/live-receipts-1.6.327/douyin-video-review-1728/media-review.json`，SHA-256 `0cf8bb1ce618c76c3a83310ed9de292adf876f02de35936441fc3a4e0954aa67`，内容是客舱内关于充电宝与锂电池乘机规则的提示。

范围仅限这条视频、这个父评论下的两层公开树；隐藏、删除、登录后才可见的更深层不在范围。原始回执与 SHA-256 在 `assets/live-receipts-1.6.356/douyin-parent-gate-1788/`。不登录、不读 Cookie 值/令牌/profile、不绕验证码、不轮换身份。
