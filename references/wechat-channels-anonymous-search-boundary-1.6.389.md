# 视频号匿名评论入口复核（1.6.389）

本轮只做匿名、无用户介入的信息获取：不读取 Cookie、令牌或浏览器 profile，不要求登录，不安装根证书，不改系统代理，不过验证码，不轮换身份，不调用付费服务。

## 直接证据

- `finder-preview` 公开预览页的 JS（`feed.4bbb0c43.js`，SHA-256 见回执）把评论点击交给 `WeixinJSBridge.openFinderView`，并提示“扫码前往微信视频号，查看评论”。页面本身没有评论列表节点。
- 此前保存的 web feed 桥接记录（`web-feed-inpage-fetch-r1/result-stub.json`）显示页面调用 `finderH5ExtTransfer`，`cgi_cmdid=5259`，目标 `/cgi-bin/micromsg-bin/pc_findergetcommentdetail`，参数含 `encrypted_objectid` 和由微信客户端桥提供的 `h5AuthToken`。匿名浏览器没有这个桥和令牌。
- 匿名 HTTP 复核：`wx.blisst.cn:23231/getcommentlist` 无凭据返回 401；JustOneAPI 的 `/api/weixin-channels/get-video-comment/v1` 以表单 POST 且空 token 返回 401 `TOKEN INVALID/UNACTIVATE`；Apify actor 的最近运行公开读取返回 401。三者都没有评论行。

回执：`work/ten-questions/q5/receipts/wxchannels-boundary-search-1.6.389/receipt.json`（含 JS 原件、哈希与上下文片段）、`work/ten-questions/q5/receipts/wxchannels-anon-api-probe-1.6.389/probe.json`。

## 搜索到的候选路线

- 本地客户端抓包/hook：`wx_channels_download`、`isfans2020/wx_channel`、`wechat-protocol`、`yangxijia111/douyin-bili-downloader` 等都能覆盖 `/channels/feed_comment_list` 或 `pc_findergetcommentdetail`，但需要运行微信客户端、注入脚本或安装证书/代理，属于本机授权路线，不是匿名网页路线。
- 付费数据 API：`okdataapi/wechat-channels-api`、`data-x-api/wechat-api`、`vulnv/wechat-channels-scraper`（Apify）、`wechat-finder.apifox.cn`、JustOneAPI、SocialToAI 等都宣称不需要平台登录态，但需要账户、OAuth、API Key 或计费；无法在“无需用户操作”的研究中直接调用。
- 公开镜像/阅读器：`r.jina.ai` 对预览页此前超时；本轮搜索没有找到可直接读取该评论列表的公开镜像。

## 结论与执行规则

匿名网页入口没有返回评论行，`comments` 必须保持空、`complete=false`。不要把扫码提示、元数据、头像或搜索摘要写成评论。遇到视频号评论是核心证据的问题时，优先说明该边界，再考虑明确标注的本地客户端路线或用户自行配置的授权 API；这两类都不计入匿名覆盖。
