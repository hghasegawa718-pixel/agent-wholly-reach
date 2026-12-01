# 1.6.365 微博深层评论实际读数与匿名边界

本项锁定 `weibo_deep_comments`，帖子 `5352434046339577`。1.6.364 的 78 方法门控只证明所有 Scrapling 方法都留下状态；它没有证明平台内容完整，也没有把任何一项变成 `complete=true`。本轮改为实际取数与接口级边界确认。

## 实际读数

使用现有 `scripts/research_weibo_comments.py` 的匿名站点访客会话（`flow=both`、`--ajax-pages 1000`、`--legacy-pages 0`）：读到 **10,987 条唯一根评论**，成功读取 1,114 页 PC AJAX 数据，页面提示总数 13,650。结果与旧记录的 11,013 条属于同一匿名公开窗口；旧数另含旧版分页，本轮未混入。全量树仍未取得，`complete=false`。

原始结果 `assets/live-receipts-1.6.365/weibo-deep-1803/weibo-comments-result.json`，SHA-256 `08a69d3f8188433e0666b75dfcb33c6cfc15e1b0143c348c93ca586468eabb27`。逐页原始响应保存在同目录。

## 新一轮边界探测

- **游标家族切换可续读**：公开 repo 形状的 URL 在 17 页、317 条评论后返回空批；在其切换后的游标 `5362659635236190` 上，16 组参数中有 5 组重新返回 20 条评论，包括 `flow=1`。这说明固定游标耗尽后仍有排序切换空间，但不能突破最终窗口。回执 `weibo-cursor-family-probe-1802/result.json`，SHA-256 `79c82157cad794052a653c699eb5a46e75fb8c674e77a6ecbf8231bb6dbe9a17`。
- **重铸匿名访客会话无效**：在游标 `5352434232985980` 上重铸 5 个新的站点签发匿名访客会话，并分别用 `flow=0/1` 请求；总计只返回同一批 4 个评论 ID。边界不是会话冷却或单个访客会话耗尽。回执 `weibo-fresh-visitor-boundary-1805/result.json`，SHA-256 `a8f029460b1e9b46a8c97f71b12c63de3b472ef72428ed363a044ba58c641a38`。
- **144 组参数组合无新增**：在窗口内游标 `5352849354525377` 上遍历 `is_show_bulletin`、`is_mix`、`fetch_level`、`flow`、`max_id_type` 共 144 组组合；每组最多 20 行，和 10,987 条已知 ID 对比，新增 ID 为 0。回执 `weibo-param-matrix-1806/result.json`，SHA-256 `481d5811b886bb9f3405729a5bd137e441752df9b2749034d1ae7aa3589c4c8d`。
- **`since_id` 不能反向取新评论**：`since_id`、`min_id`、`cursor`、`offset`、`page` 各 3 个取值共 18 组；`since_id` 组返回首页而非续页，`max_id` 设为已知最小评论 ID 时只返回该条。回执 `weibo-since-id-probe-1804/result.json`，SHA-256 `c71c4eb06d6c04348b8a7da7e58c2a002c96af8cf5ca9aec8c699bb43b56c4c0`。
- **公开 repo 的简化 URL 更浅**：`weibo_api.py` 使用的 `buildComments` 参数形状在 17 页后空批，三种 `count` 都停在 317/318 条。本插件的 `flow` + `max_id_type` 路线明显更深。回执 `weibo-repo-url-probe-1801/result.json`，SHA-256 `937a04a07d6df35d44ed2ca1ca57af6632e98b9e3e2386b73bc2b80e0c6724de`。

## 判定

`boundary_confirmed=true`，`complete=false`。10,987 条是匿名公开窗口的真实读数，提示总数 13,650 只作覆盖线索。本轮没有读取用户 Cookie、令牌、浏览器 profile，没有解题、没有轮换身份；所有访客会话均由站点匿名签发且只在进程内存中使用。深层/折叠评论仍需要登录态，插件不把采样写成全量。
