# 微信公众号评论：匿名镜像与缓存边界（1.6.263）

本页只讨论**任意第三方公众号公开文章的评论与回复**。正文继续按 [wechat-index-body-1.6.261](wechat-index-body-1.6.261.md) 的公开索引桥读取。当前技能与 Agent Wholly Reach 都不读取用户 Cookie、登录态、令牌或浏览器 profile。

## 结论

本轮把“是否存在独立于微信会话的公开镜像、缓存、归档、开源工具或索引”作为唯一目标持续调查。结论：**没有找到任何匿名可读到评论正文的路线**。所有可信路线都落到四类边界：

| 路线 | 实测/文档结果 |
| --- | --- |
| 官方 `POST /cgi-bin/comment/list` | 需要公众号账号 `access_token` 与群发返回的 `msg_data_id`，仅认证且具备留言权限的自有账号可用；公开分享 URL 不含这些凭证 |
| 开源导出工具 | wechat-article-exporter 于 2026-07-30 因上游核心接口关闭停止维护，评论导出原本就需要抓包凭证；wechat-mp-archive 的免登录模式只导正文，评论只在扫码登录公众号后台后可用；wechatdownload 的密钥由微信内置浏览器打开文章时抓取 |
| 公共网页镜像 / 搜索引擎快照 | 文章正文有公开索引，评论正文没有；精确标题、评论 ID 与中英文镜像关键词在多个搜索入口无有效结果 |
| Wayback / Common Crawl | 当前网络下 Wayback CDX 连接超时、Common Crawl 索引返回 504；记为不确定，不宣称不存在任何历史快照 |

## 直接读取边界的复核

之前已经留下接口级证据：`mp/appmsg_comment` 六个匿名变体统一返回 `ret=-3 no session`；`getcommentreply` 不带 `f=json` 返回验证壳、带 `f=json` 返回同样 `no session`；`/mp/getappmsgext` 匿名可以返回公开 `cgiDataNew` 但不返回评论、`appmsg_token` 或 `Set-Cookie`；10 篇公开文章的 `preload_comment_list` 全部为空。本轮进一步给同一批公开文章附加 `wx_header=1`、`scene=27`、`src=11&timestamp=0&signature=none&new=1` 等参数，返回页字节与哈希完全一致，仍无非空预载评论。

## 保存的证据

- 结构化回执：`assets/live-receipts-1.6.263/wechat-cache-boundary-1663/wechat-comment-cache-boundary-result.json`
- SHA-256：`293a35e86ca50cb8f634ea9f87f75631e6b05a836ad4283ed1f391c8e9779f35`
- 同目录保存上游 README 与 GitHub 搜索原文，逐项哈希：

- `5d926af5cbb7ff4fcdeb266f52cdcefae22a31972abc86734a6fb119d86f15f2` — wechat-article-exporter README master
- `ed61f4aa27aea1a180b3461bceed1f3e8480a9eb3bf8f7d9caf0dac4aa9f828d` — XunQi official-only comment research
- `82df263da5298b307879f8f18e2ace011cbc96b1e68b66f6756fd80af0075463` — wechat-mp-archive README
- `73c8ffb111012ed6665b2f99a8e52f7d9219662099095a94b4d2969c48797400` — wechatdownload README
- `01c274889e78e7a7a79f48266216f8457d294a37192a38bab270596f0cdad42a` — GitHub repository search

## 使用规则

1. 仍可匿名读正文、标题、作者、发布时间、媒体元数据与文章内图片/视频/文件；按媒体读取规则实际下载并交给模型读取。
2. 评论、回复、点赞详情不可得时记 `comments.available=false`、`complete=false`，并写明所需授权类型；不把搜索摘要或正文里的转述当作评论原文。
3. 只有用户明确提供自有公众号的官方授权连接器时，才走官方 `comment/list`；当前回合没有这一路线，也不把付费数据服务当作已可用能力。
4. 搜索入口不可用、归档索引超时或限流只能记为不确定，不写成“已验证无快照”。

