# 1.6.355 微博深层评论参数关卡边界

继续处理微博帖子 `5352434046339577`（人民日报主题 MV，页面提示约 13650 条评论）。帖子视频已在 1.6.215 实际下载并逐帧/音轨/ASR 读取，回执 `assets/live-receipts-1.6.215/weibo-video-media-adapter-1215/weibo-video-media-result.json` 中视频 SHA-256 为 `60d7d49de2c27830d9129dd8fd69375112c90685d1c6e6c2b4d18ea3e7b9ccd2`，本项不再重复下载。

## 关卡与补测

`research_scrapling_gate.py` 在 `https://m.weibo.cn/detail/5352434046339577` 跑满 26 方法：`gate_passed=true`、`missing_methods=[]`。浏览器正常渲染出正文和 20 条根评及内嵌回复，资源记录显示页面只调用 `m.weibo.cn/comments/hotflow?id=...&mid=...&max_id_type=0`。

`research_weibo_new_param_probe.py` 用站点签发的匿名访客会话（内存中使用，只记 cookie 名称）实测 15 组公开参数：`count=200`、`child_comment_count=100`、`page=2`、`lack=1`、`is_encoded=1`、四种 `max_id_type` 续页、四种 `flow` 和 `is_loader_lazyload`。结果全部不超过 20 个根 ID；续页四种 `max_id_type` 都返回 `ok=-100`，PC `flow` 变体返回 `ok=0` 但 0 行。

## 新服务候选

- `api.iosxy.top/api/v1/weibo/web/fetch_post_comments` 的公开文档列出 `post_id`、`mid`、`max_id`、`max_id_type`，匿名请求返回 HTTP 401，需要密钥；本项没有提供密钥。
- GitHub `serenido/weibo-scraper` 宣称免登录，但 README 明确是 Apify 付费 actor，需要 `APIFY_TOKEN`；未执行、未读取任何凭据。

## 边界

`boundary_confirmed=true`、`complete=false`。1.6.144 的 SDK 访客模式曾把回复扩展到 1938 个唯一节点，1.6.279 确认访客会话不能续根评；本轮新增 15 组参数仍未扩窗。深层评论继续保持服务端登录边界，提示数只作覆盖线索。回执与 SHA-256 在 `assets/live-receipts-1.6.355/weibo-deep-param-gate-1787/`。
