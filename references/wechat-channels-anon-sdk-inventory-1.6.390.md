# 视频号匿名预览 SDK 方法与元宝 token 路线复核（1.6.390）

本轮继续遵守：不登录、不读取 Cookie/令牌/浏览器 profile、不要求用户操作、不绕验证码、不轮换身份、不改系统代理或证书，不调用付费服务。

## 匿名预览 SDK 的真实方法清单

下载 `feed.4bbb0c43.js` 与 `merlin.9a5109e8.js`（哈希见回执）后确认：`baseURL` 是 `${C}/api`，其中 `C=/finder-preview`；公开 SDK 只定义两个方法：`getFeedInfo -> feed/get_feed_info` 和 `getProfileInfo -> feed/get_userpage`。没有 `getCommentList` / `get_comment_list` 或等价方法。评论按钮走 `WeixinJSBridge.openFinderView(extInfo={action:'openFinderFeed',feedID,notGetReleatedList:1,commentScene})` 和扫码提示，匿名网页不渲染评论列表。

按真实请求形状 `POST /finder-preview/api/feed/get_feed_info`，body 为 `{"baseReq":{"generalToken":""},"shortUri":"<SPH>"}`，匿名可拿到作者、描述、计数、封面、`dynamicExportId`、`commentScene`。此前某些探测用 GET 得到 401，是方法错误，不代表该端点不可用。

用得到的 `dynamicExportId` 和 `commentScene` 组合 10 种同源评论相关 POST（含 `get_comment_list`、`get_comments`、`detail`、`barrage_comment`、`get_userpage` 变体），全部返回 `ServerError: 请求异常`，没有评论行。

## 元宝匿名 token 路线

开源项目文档显示 `get_parse_result` 可用于把视频号分享链接解析为带 token/eid 的播放地址，但请求需要元宝 Web 端的会话 Cookie 与一整套动态请求头。本轮在全新匿名 Edge 浏览器里做了四种尝试：裸 POST、页面内 fetch 并补全 Web 请求头、复用页面自身 `/api/anon/login` 请求头、以及在匿名 UI 里填入链接并点击发送。结果：前三种均为 401 `{"error":{"code":"20000","message":"未知错误"}}`；第四种没有产生 `get_parse_result` 请求，页面停在未登录。没有拿到 token/eid，也没有读取 Cookie 值。

## 结论

`comments=[]`、`complete=false`。视频号匿名网页只有播放预览与元数据 SDK；原生评论 CGI 依赖微信客户端桥生成的 `h5AuthToken`。元宝解析在当前“无登录、无用户操作”前提下也不可用。付费 Key 服务和本地客户端 MITM 只能单列为授权路线，不计入匿名覆盖。

回执：`work/ten-questions/q5/receipts/wechat-channels-sdk-method-inventory-1.6.390/receipt.json`，并关联 `preview-feedinfo-post-1.6.390`、`preview-comment-variants-1.6.390`、`yuanbao-*-1.6.390` 等原始探测文件。
