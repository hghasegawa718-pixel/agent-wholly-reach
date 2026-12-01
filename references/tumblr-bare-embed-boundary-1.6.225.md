# Tumblr 裸 /post/<id> 嵌入外壳边界（1.6.225）

裸 `https://www.tumblr.com/post/<id>` 会触发 404 或真人验证；规范 `<blog>/<post_id>` 路径已有正文、notes 与媒体适配器。本轮继续找匿名解析缺口，得到一个新的、可复核的边界证据：

- `https://www.tumblr.com/oembed/1.0?url=<canonical>` 对已知规范链接返回 HTTP 200、676 字节，给出 `resolved_url=https://www.tumblr.com/staff/832577330595643392`、`author_name=Tumblr Staff` 和 embed `data-href`；裸 URL 仍 404。
- `https://embed.tumblr.com/embed/post/<id>` 和 `/v2` 不需要博客名，分别返回 HTTP 200、7968 / 52937 字节 HTML；但静态正文中没有帖子 ID、`data-href`、`data-did`、作者名或 `<article>`，它只是运行时外壳。
- 外壳 JS 显示客户端随后调用 `api.tumblr.com` 的 `/v2/blog/<blogIdentifier>/posts/<postId>/permalink`。页面内嵌站点自身发布的匿名 API token；本目标禁止读取令牌，因此没有调用该接口，也没有把 token 值写入交付文件。
- 原始 HTML 中的 token 类字段在保存前被替换为 `<REDACTED>`；只保留哈希和去敏副本。`token_persisted=false`，结果 `complete=false`。

新增 `scripts/research_tumblr_bare_embed_boundary.py` 把这个边界封装成可复用适配器：输入裸 URL 或数字 ID，输出 HTTP 状态、原始/去敏 SHA-256、静态正文标记列表，以及可选的规范链接 oEmbed 元数据。它把 shell 明确记为 `boundary`，不把元数据或运行时外壳当作正文。

## 原始回执

- 适配器回执：`assets/live-receipts-1.6.225/tumblr-bare-embed-adapter-1225/tumblr-bare-embed-boundary.json`，SHA-256 `9f55a75b3227de5a015b201de3f4fae7f6a43b5f15cfcd808886d584cd85fc02`。
- 额外接口证据汇总：`assets/live-receipts-1.6.225/tumblr-bare-embed-1225/evidence.json`，SHA-256 `eb2d3d48434e912380844324db8a1d2509cb329c6ec56c8f7e3e8a1a560bee4d`。
- 去敏 v2 外壳：`assets/live-receipts-1.6.225/tumblr-bare-embed-1225/embed-v2-redacted.html`，SHA-256 `76af8cd67d0ec854da4e67dab198b05b43769a7c4be842652e858ae040f38f76`。
- 规范链接 oEmbed 原件：`assets/live-receipts-1.6.225/tumblr-bare-embed-1225/oembed-canonical.json`，SHA-256 `7af7abb1759592ee47863c9e345aba5f5a9e1cd28641709606ade4989a74720f`。
- 路由脚本：`assets/live-receipts-1.6.225/tumblr-bare-embed-1225/embed-route.js`，SHA-256 `d6dafbb235128cac24a017b9ab35ec1c5b7975b11c108ac3c17f988b692fb745`。

## 边界

这不是裸路径全量解析的突破，而是把“外壳可读、正文不可读”的原因和接口坐标固化为可复核证据。没有读取 Cookie、用户令牌或浏览器 profile，没有绕验证码或轮换身份；oEmbed 只提供 bounded metadata，不等于正文、notes 或回复树。
