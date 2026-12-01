# 1.6.269 豆瓣小组公开 rexxar 评论树

此前豆瓣适配器从话题 HTML 提取有界回复，裸 topic 链接还要先从 explore 页规范化；私密小组和更多回复仍不可读。本轮找到公开移动 rexxar 评论接口，可以按服务端 `total` 分页读完公开根评，并按根评的 `total_replies` 继续读回复页。

## 公开依据

- [Doubak 扩展设计文档](https://github.com/Doubak/doubak-extension/blob/main/docs/designs/done/broadcast-details-and-replies.md)记录了 `personal topic` 使用 `/rexxar/api/v2/group/topic/<id>/comments`，参数为 `resp_type=c_dict&topic_id=<id>&order_by=time_asc&nested=1`，评论路线 `withCk:false`，即不附加 `ck`。
- [豆瓣小组文本数据爬虫](https://developer.cloud.tencent.com/article/2109476)说明话题回复有 `comment_id` 与 `reply_to` 层级，分页靠 `start`。

## 新增适配器

`scripts/research_douban_rexxar_tree.py --topic <公开话题URL或ID> --output-dir <目录> [--count 100] [--max-root-pages 20] [--max-reply-pages 10] [--proxy host:port] [--pause-seconds 0.1]`

- 根评：`https://m.douban.com/rexxar/api/v2/group/topic/<id>/comments?start=...&count=100&resp_type=c_dict&topic_id=<id>&order_by=time_asc&nested=1`
- 回复：`https://m.douban.com/rexxar/api/v2/group/topic/<id>/comment/<root_id>/replies?start=...&count=100`
- 去重后保存公开字段：评论 ID、父评论 ID、正文、作者公开名/ID、时间、赞数、IP 属地、折叠/删除状态、图片 URI、URI、回复提示数。原始 JSON 与 SHA-256 同目录保存。

全程匿名：不登录、不读 Cookie/令牌/profile、不绕验证码、不轮换身份、不自动重试。接口提示的 `total` 只作覆盖线索，结果固定 `complete=false`。

## 线上回执

- 话题 `506103108`：根评总数提示 258，三页读到 258 个根评；30 个有回复的根评共读到 49 条回复，合计 **307 个唯一节点**。原始回执 SHA-256 `1cf7ecb9ef184a3517e3d9f816f6c748d5d2b89d98d854d7b7099399164d7bfd`。
- 话题 `506062472`：根评总数提示 40，读到 40 根 + 21 回复，合计 **61 个唯一节点**；同一话题旧版扁平接口曾返回 61 条，两种路线读数一致。原始回执 SHA-256 `06fca4fa81cdb1897753e7db06697313f5c6ba799daa9b77cb42c6931721d21c`。
- 回执目录：`assets/live-receipts-1.6.269/douban-rexxar-tree/`、`assets/live-receipts-1.6.269/douban-rexxar-tree-2/`。

## 边界

- 这覆盖的是公开话题的匿名可读评论树；私密小组、审核中/隐藏/删除条目和站点内部全量仍不在范围。
- 回复数大于预览时才会额外请求回复端点；预览与回复页按 ID 去重，不把同一条回复算两次。
- 话题标题/正文仍可沿用既有 HTML 适配器；本适配器专注评论树。
