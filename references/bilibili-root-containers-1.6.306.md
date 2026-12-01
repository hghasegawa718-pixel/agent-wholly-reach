# B站根容器统一合并（1.6.306）

1.6.303–1.6.305 分别修复了动态树、视频双游标、专栏树的 `top_replies` 置顶容器遗漏。本轮系统核查所有 B站 评论脚本，发现早期适配器仍只从 `replies` 取根：

- `research_bilibili_wbi_union.py`
- `research_bilibili_wbi_typed_comments.py`
- `research_bilibili_comments.py`
- `research_bilibili_main_roots.py`

这些脚本早期把置顶根计入过 ID，但没有统一合并到展开队列。本版统一改为从 `replies`、`top_replies`、`top`、`hots` 四个公开容器取根。子回复端点仍只读 `replies`，因为置顶容器只出现在根页返回体。

本轮没有把结构修复冒充覆盖增长：视频 `av117629809328977` 的置顶根为 0，读数仍是 187 根 + 238 子节点 = 425；动态 `415253806` 在上一版合并置顶后是 12 根 + 14 子节点 = 26；专栏 `51021310` 的置顶根 `304364356545` 在上一版已由新逻辑覆盖。测试结果 1052 项通过。结果仍标 `complete=false`；不登录、不读 Cookie 值/令牌/browser profile，不绕验证码、不轮换身份、不调用付费服务。
