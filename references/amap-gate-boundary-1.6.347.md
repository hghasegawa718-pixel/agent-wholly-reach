# 高德 POI 评论：全方法关卡后的匿名边界（1.6.347）

按 [Scrapling 全方法必试关卡](scrapling-mandatory-gate-1.6.346.md) 对同一 POI `B00140B1Y6` 的 `https://www.amap.com/ssr/place/B00140B1Y6` 重跑：26 个方法全部有明确状态，`gate_passed=true`。

- Fetcher/Spider/AsyncFetcher 均 HTTP 200，SSR 外壳约 198 KB；StealthySession 得到约 426 KB，但站点自身评论请求匹配数为 0。
- 一次性浏览器取回同一页为 200；有状态浏览器会话在多个步骤超时，按关卡记 `not_applicable`，不据此声称平台不可达。
- `browser_save_state`/`browser_load_state` 仍按策略跳过。页面没有内嵌评论正文，匿名导航也没有触发 `getPoiComment`；未取得评论或评论媒体。

结论：`boundary_confirmed=true`、`complete=false`。1.6.326 的百度地图 28/28 闭合只是同类替代，不等同于高德原文。原始回执与逐文件 SHA-256：`assets/live-receipts-1.6.347/amap-gate-1778/manifest.json`。
