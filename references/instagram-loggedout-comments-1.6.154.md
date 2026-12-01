# Instagram 登出态网页 GraphQL 评论（1.6.154）

`scripts/research_instagram_loggedout_comments.py --post <公开帖子URL或shortcode> --limit <1-5000> --output-dir <目录> [--proxy http://host:port]` 使用随包 MIT 源 `assets/instagram-loggedout-1.6.154/instagram_scraper.py`（上游 `toolzerhub/instagram-scraper`，源文件 SHA-256 `089e7208aaca723d33f84e8fc86e68cdd408b7d8d7a761d1efb3942b4ddcc2ce`）建立一个全新的登出访客会话，读取页面自己公开的 `PolarisLoggedOutDesktopWWWPostCommentsPaginationQuery`，按站点游标翻页读根评论。

## 实测

2026-11-21 匿名实测，固定匿名代理 `http://127.0.0.1:7890`：

- 公开帖 `DfajF1zvsbl`：适配器读到 **997 条唯一根评论**（64 页回执，结果 SHA-256 `7ab20095c9f595a5ba342166e97bd17f9bc20b41225edb72b7fc1ec18527f97b`）。同一帖用上游脚本 `--limit 2000` 的另一轮会话读到 2000 条唯一评论，说明窗口受会话/分页状态影响，不能把任一读数写成全量。
- 公开帖 `DdG4RIxIPyf`：读到 300 条唯一根评论（14 页），第二个回执在 `assets/live-receipts-1.6.154/instagram-loggedout-2/`。
- 此前 `i.instagram.com/api/v1/media/.../comments/` 返回 `status=fail`、GraphQL 访客查询返回 1675002、yt-dlp 只有 0–12 条样本；这一路线首次取得大规模匿名真实评论正文、作者、时间与赞数。

## 边界与约束

- 会话只使用站点在下发的公开页面里签发的访客值和本地随机设备值；这些值只在内存，**不写入回执**。不读取用户 Cookie、令牌、登录态或浏览器 profile，不登录、不绕验证码、不轮换身份。
- 每页只留查询名、页大小、边数、是否有下一页、游标 SHA-256 与响应 JSON SHA-256；原始响应不打包。
- 只读根评；响应里的 `reply_count` 不触发子回复请求，完整回复树仍未覆盖。`complete=false`，平台提示数和单次读数都只是线索。
- 页面和 GraphQL doc id 可能随时变化；上游源保持原样打包并附 MIT 许可证，便于复核。
