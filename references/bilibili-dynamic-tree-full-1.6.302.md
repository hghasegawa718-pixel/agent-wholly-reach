# B站动态树多目标复核（1.6.302）

1.6.301 的 `research_bilibili_dynamic_tree_full.py` 在动态 `415253806`（oid 415253806，`type=11`）读到 11 根 + 14/14 子 = 25 节点。本轮用另一个当前可读目标 `236871317` 复核同一适配器，得到 12 根 + 6/6 子 = 18 节点，3 次子页请求全部 `code=0`，`children_complete=true`。两个独立目标都完整闭合，说明页码游标对 `type=11` 的子回复展开是通用路线，不是单目标偶然。

同时做了当轮可见性探测：历史目标 `411665573` 两种模式现在都是 0 行；`137649199` 返回 `code=-404`；`51021310` 返回 `code=12002`；`10879485` 只有 1 根；`236871317` 有 12 根。空间动态发现接口 `x/polymer/web-dynamic/v1/feed/space?host_mid=...` 返回 HTTP 412，`web-dynamic/v1/detail?id=415253806` 的 `items` 为 0，不能靠这两个接口自动发现可读目标。因此研究时必须先用 WBI 根页探测候选 oid，再对当前可读目标展开子树。原始回执 `assets/live-receipts-1.6.302/bilibili-dynamic-tree-full-236871317/` 和 `assets/live-receipts-1.6.302/bilibili-dynamic-visibility-probe/` 保存了结果。

结论：`type=11` 子回复用页码游标可完整闭合可见根声明的子节点；`complete` 仍保留 false，因为整棵动态树还受当轮匿名可见性限制。全程不登录、不读 Cookie/令牌/browser profile，不绕验证码、不轮换身份、不调用付费服务。
