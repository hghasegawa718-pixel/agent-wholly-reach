# 高德地图 POI 评论匿名边界（1.6.337）

- `www.amap.com/place/<id>`、`ditu.amap.com/place/<id>`、`uri.amap.com/poidetail` 返回相同 SSR 外壳，没有内嵌评论正文；`m.amap.com/place/<id>` 是 JS 资源清单，评价相关只有模块名与模板名。
- 猜测的公开 `service/comment/list`、`service/place/detail` 返回 `{"status":"8","data":"404 Not found!"}`；`m.amap.com/service/comment/list` 返回 HTTP 404。
- 官方 Web 服务 `/v3/review/list` 需要开发者 key、动态 `sig`、JS 生成的 `jscode` 和会话 Cookie，且官方说明公开 API 不含 UGC；抓包与登录态都不在本目标允许范围内。

`boundary_confirmed=true`，`complete=false`。百度地图 28/28 的同类闭合（1.6.326）仍只是替代来源，不改写高德原始评论的边界。原始回执：`assets/live-receipts-1.6.337/amap-anonymous-comment-boundary-1739/manifest.json`。
