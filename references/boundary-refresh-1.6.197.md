# 匿名接口边界复核（1.6.197）

本轮对四条仍在目标清单里的匿名路线做了一次实时复核，原始响应和 SHA-256 均入包，结果 JSON SHA-256 `fa44a31525ac48611ed16629ec9ffaf9036751a6943ec02b3d476ba304cf3b9c`。

- `from:Meta` 的 Nitter RSS 返回 200 且有 20 条 item（原始 25428 字节，`94c3310b7c6bddd50b3c9294b98679e4aba768910d5977c4ba0f4b5d6e499d15`），说明该句柄窗口当轮可用。
- `from:Google`、`from:Apple`、`from:Qwen` 全部返回 429，原始哈希分别为 `dca8f8cfa8aad72235a252c4cfbb9572b86a402545b2f01902016c026a7a447b`、`94c8aa2d1f176269dbb87b97821ff20b21eac7a9332e201c816ed1e189ed140a`、`b727c0b6b6970cb53dfab99c5e27e71290144000c3eddfb5d4775d92195d1beb`。这是限流状态，不证明账号不存在或内容不可得。
- B站动态 WBI 反向游标返回上游 -400「请求错误」（51 字节，`5cf9f0862deebb356365a779f8a49982dbd82108b33f30da748fb3b84132621a`），因此反向翻页不能扩窗。
- TikTok 同一公开视频的 yt-dlp 元数据能读出 info JSON（哈希 `7650ac757071cf65c1ad945feacb4ca054f1373b61927dce275ad50a7d27a772`），但评论数组为 0；TikWM 匿名游标仍是另一条独立的有界评论来源。

每条只做一次观察，没有登录、Cookie、令牌、浏览器 profile、验证码破解、身份轮换或自动重试；所有结果 complete=false。