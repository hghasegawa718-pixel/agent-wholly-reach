# 匿名公开端点复核（1.6.178）

2026-11-21 在固定代理 `http://127.0.0.1:7890` 下对五条此前未纳入候选的公开端点各发一次请求，原始正文与 SHA-256 保存在 `assets/live-receipts-1.6.178/anonymous-route-boundaries/`。 汇总结果: `anonymous-route-boundaries-result.json`。不登录、不读 Cookie/令牌/profile、不绕验证码、不换出口或身份。

| 端点 | 观察 | SHA-256 |
| --- | --- | --- |
| `comment.jd.com/index.php?productId=100012043978...` | 传输层 EOF / 空响应；HTTP 与 HTTPS、requests 与 curl_cffi 四种组合都失败 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`（空正文） |
| `www.amap.com/service/valueadded/deepinfo/review_list.json?id=B00155E7A7` | HTTP 200，正文 `{"status":"8","data":"404 Not found!"}` | `1234abb8152212526d0aeb1cd0612df7ad601eb41981911bc4ef553c46acc43f` |
| `www.amap.com/ssr/api/getPoiComment?id=B00155E7A7` | HTTP 200，跳 `www.amap.com/?amap_migrate_retry=1`，77568 字节站点外壳 | `d96dc5234828585aa1b820024e7994135f96cbf35ab0dde5af5150ebbb90b74b` |
| `www.kuaishou.com/graphql?query={__schema{...}}` | HTTP 400，`introspection is not allowed by Apollo Server` | `25074c19814452b611bd0bce3a51914e60dc80c803d774168a2ad2423f5b1240` |
| `www.instagram.com/p/DfajF1zvsbl/embed/captioned/` | HTTP 200，542292 字节 embed 页，没有 `edge_media_to_parent_comment` 评论节点 | `8e37991b4bffd2bffe5e7755a70196eb894c79ab9ccc6ab24994a1e946641ae8` |

另外两次同轮探测只保留摘要，不保存可能含签名参数的原始 URL：

- 淘宝 `mtop.taobao.ocean.quest.list.pc` 匿名请求返回 `FAIL_SYS_API_NOT_FOUNDED::请求API不存在`，正文 SHA-256 `af2292d616e56f4867235bcd4a29e2cdfe55e505a2be437ef3f8c15649eb0be4`；`mtop.taobao.rate.detaillist.get` 返回 `RGV587_ERROR::SM`，正文 SHA-256 `1876045a509772838eb68321c2bb8c18fe5c7a48242e2238bd90654fd7cedf65`。由公开参数计算的一次性 sign 不属于用户凭据，仍只用于这一条规划级探测。
- JD `comment.jd.com` 的 HTTP、HTTPS、requests、curl_cffi 四种组合分别为 `Empty reply from server` 与 `SSL_connect: Connection closed abruptly`，没有正文可保存。

## 结论

这些旧端点没有恢复匿名正文：京东旧评论域已不返回内容，高德旧 review 路由返回 404、SSR 评论路由落到外壳，快手关闭 GraphQL introspection，Instagram embed 页不携带评论节点。淘宝 mtop 评论/问大家端点分别报 API 不存在与风控。每一条都是接口级边界，不推断登录用户或付费服务能否读到；所有结果 `complete=false`，计数和页面外壳都不等于评论覆盖。
