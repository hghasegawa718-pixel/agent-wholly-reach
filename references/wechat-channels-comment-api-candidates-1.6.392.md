# 视频号评论 API 候选服务复核（1.6.392）

本轮只测试无需用户介入的匿名调用：不登录、不读取 Cookie/令牌/浏览器 profile、不发送 Key、不要求用户操作、不绕验证码、不改代理或证书。

新测的付费/密钥服务：OneAPI `fetch_video_comment_list` 无授权返回 body `code=401 unauthorized`；TikOmni `fetch_video_comments` 无授权返回 HTTP 401；DataXAPI `comments/list` 无 Key 返回 HTTP 400 `invalid_params`、`charged=false`。三者都没有评论行。结合此前已测的 Apify、JustOneAPI、wx.blisst.cn、okdataapi、SocialToAI，这类服务都需要账户或 Key，不能作为匿名研究入口。

新测的公开 Worker：`wx.defou.ai` 解析分享链接返回 HTTP 500 “登录态已过期，请重新登录”；`sph.litao.workers.dev` 返回 401，页面源码显示 `fetch_video_profile` 需要用户填入 Bearer credential 并存到 localStorage。HiSocial 页面宣称免 Cookie 导出视频号评论，但公开源码里没有匿名 API 端点，属于账户/积分 SaaS。

开源本地 MITM 路线（`wx_channels_download`、`isfans2020/wx_channel`、`wechat-protocol`）仍只作为授权路线记录，不计入匿名覆盖。

结论：`comments=[]`、`complete=false`。回执：`work/ten-questions/q5/receipts/comment-api-candidates-1.6.392/receipt.json`，含各服务原始响应、哈希与分类。
