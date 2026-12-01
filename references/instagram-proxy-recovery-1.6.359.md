# 1.6.359 Instagram 匿名出口恢复与主评窗口实测

本轮把 1.6.358 已封装的匿名出口路由用于 Instagram，并重新复核用户指出的四个直连失败目标。直连下 Tumblr、YouTube、Reddit、X 四个域名本轮仍然全部 `direct_status=null`；代理只是调用者提供的普通出口配置，不读取 Cookie、令牌、浏览器 profile，不绕验证码，不轮换身份，端点不写进回执。

## Scrapling 全方法关卡

两个公开帖子（`CrglvNjgBkIh`、`DfajF1zvsbl`）都在代理下通过 26 方法关卡：`gate_passed=true`、`missing_methods=[]`。包内的 `gate-summary.json` 只保留方法清单、通过状态和完整清单的 SHA-256；完整记录含本机工具端点，留在包外。

## 匿名读取结果

- 站内匿名 Relay：`PolarisLoggedOutDesktopWWWPostCommentsPaginationQuery`，`doc_id=29066632289630283`。从 10 页 151 条、60 页 975 条继续加到真实终点，147 页时 `CURSOR_EXHAUSTED`，得到 2484 条唯一主评。
- IgWatcher 公开组件：读到 292 条主评和 5 条带 `parent_id` 的真实子回复。扩大回复扫描时在第 5 页返回 HTTP 403，作为限流边界保留，不自动重试。
- 并集：匿名 Relay 2484 + IgWatcher 297，重叠 265，共 2516 个唯一节点。
- GraphQL 公开评论接口：44 条，`cursor_exhausted=true`。
- 媒体：发现 17 个媒体项，实际读取视频和图片各一项。视频下载为 MP4，抽取 4 帧并直接查看 contact sheet，音轨存在；图片做了 OCR 和可视化复核。

完整回执与逐文件 SHA-256 在 `assets/live-receipts-1.6.359/instagram-proxy-recovery-1791/manifest.json`。

## 边界

帖子公开提示 15025 条评论；匿名 Relay 在 2484 条处游标耗尽，IgWatcher 只给出有界子回复样本，扩大扫描被 403 限流。匿名窗口里的 `child_comment_count` 全为空，当前匿名子文档路由 `operations=0`。所以 `complete=false`，但匿名窗口已用尽，属于接口级边界。提示总数只作覆盖线索，不等于已读条数。

遇到这类帖子时，先用 `research_instagram_anon_comments.py` 把页数预算加到 `CURSOR_EXHAUSTED`，再用 `research_instagram_igwatcher_replies.py` 补子回复，最后用 `research_instagram_comment_union.py` 去重合并；任一路线失败都保留原状态，不把样本写成全量。
