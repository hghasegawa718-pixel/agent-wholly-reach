# 匿名边界与补充样本（1.6.158）

本目录收拢上一轮已经实测但没有进包，以及本轮新增的接口级边界。所有原始响应中的站点临时值都不写入交付包；保存的是投影、边界说明和 SHA-256。样本始终是 `complete=false`，平台提示总数不是覆盖证明。

- `bilibili-dynamic-legacy-pn-probe.json` — SHA-256 `3db64899417d3e6418fa64caf1a5cff42488dd4884ed97d5e254abf7928ced95`
- `dianping-review-window-boundary.json` — SHA-256 `dbc9bdf0b135efaaacf26872775d4c96e4af62fbaf3dfe196e7baf1f21bb136d`
- `douyin-reply-legacy-probe.json` — SHA-256 `52f60412f2afc80929424efeda041784f929b85e62b2188c91264c813997bf34`
- `instagram-child-reply-script-scan.json` — SHA-256 `63170d7eb3a58151e9d17f36ebd03cd457448aa7c76df3bf3de44deacac261f0`
- `instagram-igwatcher-replies-result.json` — SHA-256 `e5e09f7921d62310d5d7ab6827293e6bab703a2847f27d3190e7bdf099fea66a`
- `xhs-guest-direct-boundary.json` — SHA-256 `4973aa1829537f9e25b1b80bca5765759b71b7dd653f9e8b0b9e0cac02839571`

## Instagram 子回复

`instagram-igwatcher-replies-result.json` 是固定匿名代理下的新深跑：同一公开帖子读到 292 条根评、10 条子回复，20 个根评页游标仍有下一页，服务返回 `cursor_exhausted` 只是本次预算内的停止原因。子回复数低于根评的 `reply_count` 提示，不能据此宣称完整树。原始回执 SHA-256 `e5e09f7921d62310d5d7ab6827293e6bab703a2847f27d3190e7bdf099fea66a`。

`instagram-child-reply-script-scan.json` 记录：匿名访客会话打开公开帖子后，页面可见根评论查询，但扫描发现的全部 599 个脚本包中都没有 `child_comments_connection`、子回复查询名或根评论 doc_id；把现有 `PolarisPostRootQuery` 的 `hoisted_comment_id` / `hoisted_reply_id` 变量改为真实评论 ID 也不返回子回复节点。这是一次接口级搜索边界，不表示所有未来版本都不可能变化。

## 其他边界

- XHS：直接调用 OpenMediaCrawl 访客初始化绕过了 CLI 的 `AUTH_REQUIRED` 门，但小红书在 HTTP 461 要求人机验证。按约束不绕验证码，因此仍只有公开 DOM 的有界样本。
- 抖音：旧版 `iesdouyin` 回复路径报 `Url doesn't match`；`aweme.snssdk.com` 回复接口返回空评论加 `-99999`；`www.douyin.com` 的裸回复端点返回 0 字节。
- B站动态：旧版 `/x/v2/reply?...pn=` 在所有排序和页号下返回 `code=-400`，不能代替 WBI 窗口。
- 大众点评：公开点评列表页调用了 `outsidesiftedreviewlist.bin`，匿名渲染文本仍是「暂无评价」，`.review-card` 为 0；原始浏览器捕获不打包，只保存外壳文件哈希和投影。

全部过程不登录、不读用户 Cookie/令牌/profile、不绕验证码、不轮换身份或出口。
