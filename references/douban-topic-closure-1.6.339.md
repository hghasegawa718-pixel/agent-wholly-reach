# 豆瓣小组公开话题评论树与图片闭包（1.6.339）

此前豆瓣小组只记为有界样本。本轮对两个公开话题重新联网实测，评论树已与接口提示数、话题自身 `comments_count` 三项对齐，87 张主题图片全部实际下载并查看缩略拼图；私密小组和裸 topic URL 仍在范围外。

## 闭包结果

| 话题 | 根评提示/实读 | 回复提示/实读 | 唯一节点 | `comments_count` | 判定 |
| --- | --- | --- | --- | --- | --- |
| 506103108 | 274 / 274 | 54 / 54（32 个父评） | 328 | 328 | `complete=true` |
| 506062472 | 42 / 42 | 22 / 22（14 个父评） | 64 | 64 | `complete=true` |

根评来自 `https://m.douban.com/rexxar/api/v2/group/topic/<id>/comments?start=...&count=100&resp_type=c_dict&topic_id=<id>&order_by=time_asc&nested=1`；有提示回复数的根评继续读 `.../comment/<root_id>/replies?start=...&count=100`。所有页面 HTTP 200，保存文件哈希与回执登记一致。闭包证书脚本核对根评去重数、每个父评的回复去重数与 `total`、分页 start 连续性、根/回复 ID 不重叠，以及话题 `comments_count`，全部通过才输出 `complete=true`。

命令：

```text
python scripts/research_douban_rexxar_tree.py --topic 506103108 --output-dir <目录> --proxy http://127.0.0.1:7890
python scripts/research_douban_topic_closure.py --result-dir <目录> --media-receipt <媒体回执>
```

## 图片实际读取

两个话题分别声明 34 和 53 张图片。首次请求 `img9.doubanio.com` 返回 HTTP 418，空正文；加入正常浏览器 `Referer: https://www.douban.com/` 后 87/87 返回 200 `image/jpeg`，合计 16,552,258 字节，每张都有独立 SHA-256。缩略拼图 `topic-*/contact-sheet.jpg` 已实际查看：506103108 为住宅改造、客厅/厨房/楼梯/花园/卧室照片，506062472 为俄罗斯冬季旅行、城市建筑、教堂装饰、博物馆画作、餐饮与北境景观。图片证据只说明画面内容，不推断帖子未声明的事实。

## 边界

- 裸 `https://www.douban.com/group/topic/506103108/` 返回 HTTP 403 无权限页；Jina 包装读到的也是“没有权限”，`boundary/bare_topic_www.txt` 与 `boundary/bare_topic_jina.txt` 保留原文。
- `https://www.douban.com/group/explore` 匿名 200，可从第一方公开链接规范化话题；这是进入公开话题的入口，不表示私密小组可读。
- 私密小组、审核中/隐藏/删除内容以及站点内部全量不在两个公开话题的闭包范围。不登录、不读 Cookie/令牌/profile、不绕验证码、不轮换身份、不自动重试。

原始回执清单：[manifest.json](assets/live-receipts-1.6.339/douban-topic-closure-1755/manifest.json)，SHA-256 `d64ac51ee3b30e9bdd126aa82703bbbe11fa5be94a42d4f7cc164bea649fe525`。
