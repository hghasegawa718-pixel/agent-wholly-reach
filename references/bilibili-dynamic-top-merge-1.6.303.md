# B站动态置顶评论合并（1.6.303）

B站 `x/v2/reply/wbi/main` 的返回体有独立的 `top_replies` 容器，置顶评论不会出现在 `replies` 分页里。此前 `research_bilibili_dynamic_tree_full.py` 只读 `replies`，因此漏掉置顶根。

本版把 `top_replies` 合并进根节点集合，并记录 `is_top`。对动态 `415253806` 的探测显示 `top_replies` 有一条不在 `replies` 中的根 `4127288867`。合并后同一目标从 11 根 + 14 子 = 25 节点提升到 12 根 + 14 子 = **26 节点**，`children_complete=true`，9 次子页请求全部 `code=0`。视频目标 `117629809328977` 的 `top_replies` 为 0，动态 `236871317` 也为 0，说明这是部分动态才有的容器，必须逐轮检查。

原始回执 `assets/live-receipts-1.6.303/bilibili-dynamic-tree-top-415253806/`；置顶容器探测见 `assets/live-receipts-1.6.303/bilibili-top-replies-probe/top-replies-result.json`。结果仍标 `complete=false`：合并置顶只覆盖当前匿名可见的容器，不证明整棵动态树完整。全程不登录、不读 Cookie/令牌/browser profile，不绕验证码、不轮换身份、不调用付费服务。
