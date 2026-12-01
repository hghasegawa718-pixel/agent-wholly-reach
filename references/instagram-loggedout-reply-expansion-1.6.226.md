# 1.6.226 Instagram 匿名回复控制的接口边界

本轮围绕 Instagram 完整子回复树继续做匿名实测，回执在 `assets/live-receipts-1.6.226/instagram/`。没有使用用户 Cookie、登录态、令牌或浏览器 profile，也没有绕验证码。

| 证据 | SHA-256 | 结论 |
| --- | --- | --- |
| `rest-boundary-probe.json` | `b32035621412b041faba113d3bb81f303acfde01c334ec42ba086b989392ae43` | `i.instagram.com/api/v1/media/<id>/comments/` HTTP 200 但 `status=fail`；`www.instagram.com/api/v1/media/<id>/comments/` 返回 406,310 字节 HTML 外壳；两处 `/info/` 401。 |
| `homepage-script-scan.json` | `03a4ba446eacadfcd3de84333ca77da1efd5efff2b8a66040ce2d78698eecff6` | 匿名首页 54 个脚本中发现 `PolarisLoggedOut`、`ChildCommentsInfoEdge`、`getChildCommentsConnectionID` 等符号，以及若干数字 ID；未定位到可直接调用的匿名子回复查询 doc_id。 |
| `reply-control-triggers.json` | `e802e40495e5ced9a12d2d3d99020ea6d83b0f7de9b437f89d6fb2485fd2b3f5` | 访客页面出现 20 个“回复”控件，点击 8 个。 |
| `reply-control-graphql-metadata.json` | `e7e189c2ac56a143b9afb926e5e6eb50278e736762a0b76253b1184b3559e814` | 点击后只出现 `PolarisLoggedOutDynamicDialogQuery`（doc_id 27598155473139358）与登录插页实验查询，没有子评论查询；站点生成的匿名标识与原始响应正文已去敏。 |
| `reply-control-page-text.txt` | `aae7cc0b43767e3a6b520968164668b80205b3a1a5dfcb783285a03bf7bf3461` | 页面明确显示登录/注册插页，根评论可见，子回复未展开。 |

结论：当前访客路径只能读到根评论样本；点击回复打开动态对话/登录插页，不能得到 `parent_comment_id` 子回复节点。这与既有匿名 GraphQL comments 查询、SSR 样本和 yt-dlp 有界评论互不冲突。第三方 Actor 契约仍在 `references/instagram-reply-tree-1.6.118.md`，它要求用户自备密钥，本轮没有调用。结果继续标 `complete=false`，不得把提示的子回复计数当成已读节点。

