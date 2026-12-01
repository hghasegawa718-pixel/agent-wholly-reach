# 匿名候选与窗口边界（1.6.162）

固定匿名代理 `http://127.0.0.1:7890` 下，本轮对四条候选路线实测并保存原始结果哈希；均**没有**扩大匿名覆盖，也没有读取用户 Cookie、令牌、profile，没有绕验证码或换出口。

## 快手两条匿名窗口已饱和

同一帖子 `3x939pzdn2kawvw`：

- `@ikenxuan/amagi` H5 签名评论路线请求 500 条，实际 32 根 + 17 子 = 49 节点，提示 51，`next_pcursor=no_more`，`stop_reason=bounded_request`，`complete=false`。回执 SHA-256 `d4ab16a05aea83ae192a76bcffa9336e9e659147470fd9fa8e202044fdda034e`。
- Tesla 公开 GraphQL 路由 `--max-pages 100 --sub-pages 20`，实际 25 根 + 7 子 = 32 节点，根提示 51，根与子分页均 `pagination_exhausted=true`，`complete=false`。回执 SHA-256 `bfea3cbc2ffd1c10a38113affd9ff9cbde6f2b17ae5d7b8bdc2f8043ccfa8681`。

两条路线的集合不同但都已到各自窗口末端；不能把提示 51 写成已读 51，也不能把两条窗口并集写成完整回复树。

## Hugging Face Reddit 归档不覆盖当前帖子

`fddemarco/pushshift-reddit-comments` 与镜像 `roofahmanahil4/pushshift-reddit-comments` 的 Parquet 文件从 2012-01 到 2016-02。用 datasets-server `/filter` 的正确引用语法 `where="link_id"='t3_1xtzyoo'` 返回 HTTP 200、`num_rows_total=0`、`rows=[]`。回执 SHA-256 `259410dc00f1ac8aaf1a893bfb1d55348bb1d7e3217b1d733b5c1c261d7325a9`。其余近期候选要么没有 `link_id`（只有 subreddit/body/score），要么需要认证。这条归档路线对 2025/2026 的帖子无效，现有 Reddit GQL 六排序窗口仍是匿名主线。

## fetcher.sh 是匿名但付费的授权路线

`https://fetcher.sh/llms.txt` 公开目录列 11 个主机、111 个 GET，覆盖 Instagram、Reddit、X、TikTok、YouTube、Yelp、Google Search 等；`GET /api/post/1xtzyoo` 无凭据返回 HTTP 402 并带 `payment-required` 挑战。回执 SHA-256 `5de643839e69c70bbd209753070b60a83c57261c297de1f1a6d4cf703c4a25ca`。

这是 x402 按次付费、无账号的数据服务，不是免费匿名突破；本轮未付款、未调用成功响应。后续若用户自行提供付款能力，可作为 licensed 候选计划项，不能算已取得正文或完整树。

## TikTok 回复适配器的硬上界

`scripts/research_tiktok_direct_replies.py` 的 `--max-pages` 合法范围是 1..100。本轮尝试 1000 页在发送前被参数边界拒绝，没有产生新回执；1.6.157 的 188/200 回复仍是当前匿名样本上限。
