# GitHub 经验复核：视频号评论仍走客户端桥（1.6.394）

按用户要求去 GitHub 搜经验：用 Sourcegraph 公开代码搜索定位 `h5AuthToken`、`pc_findergetcommentdetail`、`generalToken`，再读取原始仓库文件。结论和我们前几轮的接口证据一致。

`3441293738/creatorhub` 的评论协议模块写明真实链路：`feedTransferService.finderGetCommentList` → `finderH5ExtTransfer` → `/cgi-bin/micromsg-bin/pc_findergetcommentlist`（`cgi_cmdid=10753`，`scope=finderInteraction`），响应经 `jsapi_resp.resp_json` 解出 `commentInfo`/`lastBuffer`。但它的采集器要求已经打开的微信 PC `/web/pages/*` 页面，并通过 CDP 复用页面加载的 WXU 服务导出；这是本机客户端路线，不是匿名网页接口。

`kangarooking/kangarooking-skills`、`x554960766/wechat-mp-tools` 和 `ltaoo/wx_channels_download` 的元宝解析路线都依赖 `hy_user`/`hy_token` 登录 Cookie 或用户自有 API Key；同样不满足“无需登录、无需用户操作”。

实测把 creatorhub 文档里的两个 CGI 路径直接在 `channels.weixin.qq.com` 上 POST（原始体和带 `h5AuthToken` 的包装体）全部返回 `Cannot POST`，再次确认这些 CGI 不在公开网站上。

本轮没有登录、读 Cookie/令牌、发 Key、要求用户操作，也没有改代理或证书。结论：`comments=[]`、`complete=false`。回执见 `work/ten-questions/q5/receipts/github-experience-1.6.394/receipt.json`，含原始仓库文件与哈希。
