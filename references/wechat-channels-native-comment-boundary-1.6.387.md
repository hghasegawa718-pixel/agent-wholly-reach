# 视频号原生评论列表的连续复核边界（1.6.387）

1.6.386 之后没有停止在“接口名存在”这一层。本轮新增一个**提示 8 条评论**的公开目标 `AYtAz05zXv`，并再次跑完 Scrapling 的 78 个记录方法：`work/ten-questions/q5/receipts/scrapling-full-gate-wechat-channels-aytaz05zxv-r1/scrapling-full-gate-manifest.json`。结果 `gate_passed=true`、`missing_methods=[]`，状态为 attempted 76、error 4、not_applicable 2、policy_skipped 2。MCP 浏览器渲染只出现视频描述、作者、互动计数、头像与扫码遮罩，没有任何评论行，因此 `comments=[]`、`complete=false`。

此前对 `/web/api/feed/*` 的同源测试已经失败；本轮又对预览页自己的 `/finder-preview/api/feed/*` 前缀做了 9 个同源请求：`work/ten-questions/q5/receipts/finder-preview-inpage-comment-contract-r1/result.json`。`get_feed_info` 的 GET 返回 HTTP 401 `permission verification failed`；评论列表、feed detail 与 barrage_comment 的 POST 变体返回 `ServerError 请求异常`；跨前缀的 `/web/api/feed/get_comment_list` 仍是 `Forbidden resource`。9 个请求都没有返回评论行。

站点 JS 给出了原生评论调用的真实条件。`ExtTransferService.needLogin` 等于 `!envSupport.CLIENT_AUTH`；`retryAuth()` 只调用 `WeixinJSBridge.invoke("finderH5Auth")`，由微信客户端返回 `h5AuthToken`。桥接桩记录到真实调用 `/cgi-bin/micromsg-bin/pc_findergetcommentdetail`、`cgi_cmdid=5259`，token 已脱敏；匿名页没有 `WeixinJSBridge`、`IlinkJSBridge` 或 `WXU`。这说明原生评论列表依赖微信客户端桥接与客户端签发的认证值，匿名网页无法凭接口名直接调用。

另外找到两条**不要求微信账号或平台 Cookie**的公开数据服务路线。DataXAPI 官方目录列出 `wechat_channels.videos.comments.list`（约 24 条/页、最多 30 条、$0.02/次）和 `wechat_channels.comments.replies.list`（$0.015/次），文档明确“不需要微信视频号账号或 Cookie”，但需要用户自己的 DataXAPI Key；SocialToAI 也有视频号页面。本轮只匿名读取官方文档与哈希，没有读取 Key 值、没有发付费调用。可规划的适配器命令：

```text
python scripts/research_dataxapi.py --gap wechat_channels_comments   --output-dir <新目录> --send   # 仅在用户提供并授权 DATAXAPI_API_KEY 时使用
```

原始页面与哈希：`work/ten-questions/q5/receipts/licensed-comment-contracts-r1/`。授权服务能补上平台侧缺口，但它的返回不能反向证明匿名站点可达；没有真实评论行时仍不得把 `comments` 写成非空。

okdata 的 raw 文档抓取分别超时与连接重置，未作为已核实证据。所有结论只覆盖匿名、不登录、不读 Cookie/令牌/profile、不绕验证码、不轮换身份的条件。
