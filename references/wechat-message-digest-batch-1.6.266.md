# 微信留言读取的批量回执模式与引用短句（1.6.266）

本页补充 [wechat-message-digest-1.6.265](wechat-message-digest-1.6.265.md)。评论接口仍匿名关闭；这里扩大的是同一批公开文章里可读的留言文本类型，并让适配器能一次复用多份既有回执。

## 新增能力

- `--from-dir <目录>`：递归扫描该目录下的 `wechat-index-body-result.json`，按 `canonical_url` 去重，一次解析多批公开索引回执；不产生新网络请求，也不绕百度安全验证。
- 引用短句解析：文章里整行使用中文引号的读者留言（例如“都是好样的！”“真是个好老师！”）作为 `quoted_messages` 单独保存。过滤“阅读原文”“打开小程序”等界面文字，短于 3 字的行不收。
- 引用短句标为作者挑选的片段，和编号问/答一样 `complete=false`，不冒充评论树。

## 本轮实测

复用上一轮三组公开索引回执，得到 **12 篇文章、484 条编号问答、11 条引用短句**。引用短句里包含“都是好样的！”“以后鲁超，也让我们的姑娘去踢！”“真是个好老师！”“超级无敌巨巨巨巨好！”“加油，越来越好！”“博中，绽放2026！”等，来自学校公众号的“暖心留言精选”文章；另有几条是微信新功能报道里引用的网友评论。

## 回执与顺序

- `assets/live-receipts-1.6.266/wechat-message-digest-batch-1666/wechat-message-digest-result.json`
- SHA-256 `a67c98cec6eddfec33bc19ac24ba95f867831d69f063a33fdaa1508672fcedcb`

```text
python scripts/research_wechat_message_digest.py --from-dir <已有回执目录> --output-dir <输出目录>
```

不登录、不读 Cookie/令牌/浏览器 profile、不绕验证码，结果保持 `complete=false`。
