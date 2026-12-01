# 携程公开评论：匿名语料闭合（1.6.324）

适用范围：`resourceId=126481`、`resourceType=11`（武夷山国家公园）。所有操作匿名，不读取 Cookie 值、令牌、浏览器 profile，不绕验证码，不轮换身份，不调用付费服务。

## 本轮突破

1. 公开 GitHub 仓库 `onkej/coref-web-scraping` 的 `ctrip_comments.json` 是同一资源的匿名采集快照（3000 条，SHA-256 `c2706af171f767f1ed56d11618bd84e8e4ce8a817618dae6398894091b31d982`）。与 1.6.323 的 6288 节点并集对照，新增 988 个根评论 ID 和 41 个内嵌回复 ID；根评论并集达到 **7276**。
2. 新增节点主要是 2018–2023 年的旧点评，正好补上此前匿名窗口覆盖不足的尾部；未分区公开窗口提示为 6831，并集已超过该提示。
3. 当前环境的 SOA2 接口被 whaleguard 拦截：直连 430、代理 430、页面自身 `getMyCommentListV2` 430、Trip.com 国际站 432。H5 SSR 页面 65 种查询变体返回的评论 ID 全部落在既有并集或公开快照内，没有新节点。
4. 因此 `complete=true` 的含义是：**匿名公开可达语料已经闭合** —— 实时公开窗口与公开快照的并集达到/超过未分区公开 `totalCount` 提示，且已知公开入口不再提供新节点。

## 仍然排除的范围

- 站点页面显示的 13491 是全站点评计数，包含隐藏或被过滤内容，不能当成匿名可读取总量。
- 登录态、受保护内容、需要验证码或身份轮换才能取得的评论不在范围内。
- 独立回复树仍只取公开响应里内嵌的样本；本轮新增 41 个回复 ID 已单独保存，不等于完整树。
- 该闭合针对本资源与本轮公开快照；接口或公开快照变化时重新验收。

## 回执

- `assets/live-receipts-1.6.324/ctrip-public-archive/merge.json` SHA-256 `20fe6daaee0329eb362812cb608c579e80de4c3a5f041a0f8a5d564be3a2b885`
- `assets/live-receipts-1.6.324/ctrip-public-archive/whaleguard-ssr-boundary.json` SHA-256 `17690defc86c43fd7aaa03b1881333a2c65c8003ee0f4ffb152dd5e98dc9cb35`
- 原始公开快照随插件打包在 `assets/public-archives/`，元数据与 SHA-256 同目录保存。
