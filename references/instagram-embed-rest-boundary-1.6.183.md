# Instagram embed 到 REST 评论的匿名边界（1.6.183）

公开 embed 页 `p/DfajF1zvsbl/embed/captioned/` 的 `data-media-id` 给出 media id `4024683550010689253`（embed 原始正文 SHA-256 `fca640bc3a963b7bac17b062cc3f66fd0ef5819f53aab2dd46017cee314a1137`）。用该公开 id 对三个匿名 REST 评论入口各请求一次，固定代理，不登录、不读 Cookie/令牌/profile、不绕验证码、不轮换身份、无重试。

| 入口 | HTTP | 结果 | SHA-256 |
| --- | --- | --- | --- |
| `www.instagram.com/api/v1/media/<id>/comments/?count=20` + 站点 App ID | 200 | HTML 登录外壳，0 条评论 | `48dca008b1da79f9ac17597fca8ca1fedf1109c7f171452ca7f4c9f68cf048ab` |
| 同上，无 App ID | 200 | HTML 登录外壳，0 条评论 | `ad00910f40b408d8d0f5470103a3c2c334ea074df9908b2bc2fc0497ff3d1f43` |
| `i.instagram.com/api/v1/media/<id>/comments/?count=20` + Android UA | 200 | `status=fail`，0 条评论 | `92afa60c10ee8b0a97cf8a98af662a9d3f02703ecd3d36c7676c979bccd5d6a4` |

完整原始正文在 `assets/live-receipts-1.6.183/instagram-embed-rest-boundary/`。这说明公开 embed 暴露的 media id 不足以让当前匿名 REST 接口返回评论正文；既有第三方公开样本仍是有界的，不因此变成全量。所有结果 `complete=false`。用法：`python scripts/research_instagram_embed_rest_boundary_1183.py --output-dir <目录> --proxy http://127.0.0.1:7890`。