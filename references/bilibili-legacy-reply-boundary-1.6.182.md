# B站旧版评论区端点边界（1.6.182）

对动态 `411665573`（评论类型 11）用旧版公开端点 `x/v2/reply` 发送 9 次匿名请求：`sort=0/1/2` × `pn=1/2/3`，`ps=20`，`nohot=0`。固定代理、浏览器 UA、无 Cookie/令牌/profile、无验证码处理、无重试或身份轮换。

- `sort=0`：三次请求正文相同，均为 0 条根评、`page.count=0`。
- `sort=1/2`：仅第 1 页各返回 3 条根评，第 2、3 页为空；两页集合相同。
- 9 次请求合计 **3 个唯一根评 ID**，与包内既有资产全部重合；`page.count=2125` 只是提示数，匿名窗口没有接近这个数。

这与此前 WBI `main` 的 20 节点窗口是两条独立边界，旧版端点没有扩大动态评论覆盖。原始响应 SHA-256 与逐页明细在 `assets/live-receipts-1.6.182/bilibili-legacy-reply-boundary/`，结果 `complete=false`。空页样例 SHA-256 `ae076cdbbff2fcef2f51e024079085f67e78ed3671f8570c67c6eb6d4a74e6ab`。用法：`python scripts/research_bilibili_legacy_reply_boundary_1182.py --output-dir <目录> --proxy http://127.0.0.1:7890`。