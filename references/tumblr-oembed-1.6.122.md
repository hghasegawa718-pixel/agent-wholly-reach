# Tumblr 第一方 oEmbed 规范链接元数据（1.6.122）

2026-11-20 匿名实测。第一方 `https://www.tumblr.com/oembed/1.0?url=...&format=json` 对已知的 `<blog>/<post_id>` 规范链接返回 HTTP 200，给出规范 URL、显示作者、embed token 和 embed 页面地址；对裸 `/post/<id>` 返回 HTTP 404，不能凭帖子 ID 猜博客名。

## 可用路线

```text
python scripts/research_tumblr_oembed.py --url https://nostalgebraist.tumblr.com/post/682571098666205184 --proxy http://127.0.0.1:7890 --output-dir <新目录>
```

也接受 `https://www.tumblr.com/<blog>/<post_id>[/<slug>]`；适配器统一成一个不含 slug 的规范链接。原始响应、状态、SHA-256 和 `complete=false` 写入输出目录。

本轮线上读数：HTTP 200，790 字节，SHA-256 `82c4122957821d4fb553d527041ccc8cb9bae9332eab0ced90ae11376c56ba22`；`resolved_url` 为 `https://www.tumblr.com/nostalgebraist/682571098666205184/dalle2-comments`，`author_name` 为 `trees are harlequins, words are harlequins`，embed `data-did` 长度 40。随后读取 `embed.tumblr.com/embed/post/.../v2` 得到 HTTP 200、152843 字节原始页面，SHA-256 `04fcc1115bd44c3f2e59f97055896b26d410b5335e7c593663c5cec31db2ef27`。

## 边界

- oEmbed 只返回元数据与 embed 凭据；正文、notes 和回复树仍由 `research_tumblr_post.py`、`research_tumblr_canonical_notes.py`、`research_tumblr_thread.py` 等既有适配器读取。
- 裸 `/post/832577330595643392` 的 oEmbed 为 HTTP 404；同批直接 GET 也是 404，无可用的规范链接重定向。既有 `research_tumblr_resolve.py` 的公开索引回退仍负责从公开搜索结果补博客名，索引未命中时保留失败证据。
- 不读取 Cookie、令牌、浏览器 profile；不绕验证码或真人验证。代理只是网络出口选择，不代表账号身份。
- 所有结果 `complete=false`，不能把 embed 页面或元数据当成完整正文/评论覆盖。

原始回执与哈希：`assets/tumblr-oembed-1.6.122/`（`oembed.json`、`canonical-result.json`、`bare-result.json`、`bare-path-headers.json`）。
