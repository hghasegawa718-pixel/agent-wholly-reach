# 1.6.341 京东 / 淘宝商品评价与问大家匿名边界

本轮针对 `100012043978`（京东）和 `674682735129`（淘宝）做新鲜匿名复核。观察用一次性浏览器上下文完成，只读取白名单请求字段和响应正文；站点签名字段、登录态、Cookie 值、token 值、浏览器 profile 均未读取、未保存、未重放。

## 京东：站点自己签名也进不了评价正文

- 新版评价路由 `m-rate/rate-list`、`rate-list-new`、`listInitial` 都由页面脚本自行生成 `h5st` 并 POST `https://api.m.jd.com/getRateList`（`appid=m-rate-qa`、`functionId=getRateList`）。三个入口的响应都是 HTTP 403、0 字节。
- 移动端商品页滚动后，页面脚本自行请求 `https://api.m.jd.com/ware/comment/getCommentList`（`functionId=comment_getCommentList`），HTTP 200 但业务体是 `code=601`，提示“活动太火爆了…请返回上一页重新尝试”。
- 同页“问大家” `https://api.m.jd.com/ware/qa/getInfo`（`functionId=ware_qa`）同为 HTTP 200、`code=601`。
- 旧 `wq.jd.com/commodity/comment/getcommentlist`、`club.jd.com/comment/productPageComments.action` 和直接 `api.m.jd.com` 请求分别得到 403 / 444 / `code=1 no access`。

这说明匿名窗口不是参数选错或签名没伪造，而是站点在当前出口和匿名上下文下拿不到评价正文。`boundary_confirmed=true`，`complete=false`；商品元数据、公开图片/视频的既有适配器不受影响。

## 淘宝：商品页、详情 API、旧评价页与公共阅读器都落登录墙

- PC `item.taobao.com/item.htm` 匿名导航 302 到 `login.taobao.com/havanaone/login/login.htm`，页面持续轮询二维码状态，没有发出公开评价或问大家列表请求。
- 移动端 `h5.m.taobao.com/awp/core/detail.htm` 发出的 `mtop.taobao.detail.data.get` 表面 HTTP 200，业务体为 `RGV587_ERROR::SM` 并给出登录 URL；`main.m.taobao.com/detail/home` 直接 302。
- 旧 `rate.taobao.com/feedRateList.htm`、`feedRateList.do` 和 `rate.tmall.com/list_detail_rate.htm` 都是 HTTP 200 的 `RGV587` 登录跳转壳，没有评价正文。
- `r.jina.ai` 公共阅读器读取上述页面时，最终 URL 同样落到淘宝登录页。

`boundary_confirmed=true`，`complete=false`。搜索索引中的商品标题或摘要不能当作评价原文；公开可见的元数据也不是完整评价树。

## 回执

脱敏回执和原始文件 SHA-256 见 [manifest.json](assets/live-receipts-1.6.341/jd-taobao-review-boundary-1761/manifest.json)。带站点签名或风险 token 形态字段的原始响应只留在工作区证据目录，按哈希引用，不进入插件包，也不作为可复用登录凭据。

可离线复核：

```text
python scripts/research_commerce_review_boundary_1761.py --receipts assets/live-receipts-1.6.341/jd-taobao-review-boundary-1761
```
