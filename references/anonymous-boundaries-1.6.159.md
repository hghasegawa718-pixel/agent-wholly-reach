# Instagram 匿名 REST 边界（1.6.159）

在一个全新匿名访客会话中，对公开帖子 `DfajF1zvsbl` 的带回复提示根评 `17963802273011304` 探测站内移动 Web REST 评论端点。`comment_id`、`parent_comment_id`、`reply_to_comment_id` 三种查询参数都返回 HTTP 302；根评回复路径 `/comments/<root>/replies/` 返回 404；公开评论 permalink `/p/<shortcode>/c/<root>/` 同样返回 302。返回正文没有保存进交付包，只记录状态与接口形状。

证据：`assets/anonymous-boundaries-1.6.159/instagram-rest-comment-boundary.json`，SHA-256 `df3675ace5ad8095d1892ea92a464fbc6468c8f71f28089c8f278c23fbc58b7f`。`complete=false`。过程不登录、不读用户 Cookie/令牌/profile、不绕验证码、不轮换身份或出口。

这不改变现有 IgWatcher 有界样本的价值，也不能把该样本当成完整回复树。
