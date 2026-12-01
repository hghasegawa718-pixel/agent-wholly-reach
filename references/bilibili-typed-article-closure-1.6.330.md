# B站专栏 typed 评论闭合（1.6.330）

适用文章评论 oid `10879485`（`type=12`）。适配器 `research_bilibili_wbi_typed_comments.py` 使用站点公开 WBI 端点，匿名读取两种公开排序；不登录，不读 Cookie 值、令牌、浏览器 profile，不绕验证码。

## 实测结果

- 本轮重新实测：4 个唯一评论节点，公开 `all_count=4`，2 份原始回执 HTTP 200、`code=0`。
- 适配器在节点数达到提示且回执干净时输出 `complete=true`。
- 只覆盖该 oid 的匿名公开评论语料；隐藏、删除、更深层回复和其他 oid 不在范围内。

## 回执

- `assets/live-receipts-1.6.330/bilibili-typed-article-closure/closure.json` SHA-256 见同目录 `manifest.json`。
