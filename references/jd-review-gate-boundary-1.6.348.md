# 京东商品评价与问大家：全方法关卡后的新边界（1.6.348）

按 [Scrapling 全方法必试关卡](scrapling-mandatory-gate-1.6.346.md) 对 `100012043978` 重跑：26 个方法均留下状态，`gate_passed=true`。

- 移动端 `item.m.jd.com/product/100012043978.html` 匿名返回 200、290525 字节，但页面配置明确 `commentFloor:false`、`commentReply:false`、`commentsShowFlag:false`，评论地板不向匿名网页开放。
- REA 浏览器场景证据 `ev_95b41c8be99903196acb73d35d45b7217fe0404edbd7eccef2720b62b292b1a3` 显示 PC 商品页跳 `pc-frequent-pro.pf.jd.com/?from=pc_item&reason=403`（频控页），没有进入商品页。
- 直接请求 `pc_club_productPageComments` 返回 HTTP 444；`getLegoWareDetailComment` 与 `appid=item-v3` 的旧评价接口返回 HTTP 403 空正文。Jina 阅读器本轮 ConnectTimeout。
- 关卡中的一次性浏览器与 Fetcher 可读商品页，但未触发评论正文请求；没有取得评价、问大家、追评或评论媒体。

结论：`boundary_confirmed=true`、`complete=false`。回执与逐文件 SHA-256：`assets/live-receipts-1.6.348/jd-gate-1780/manifest.json`。
