# B站动态 WBI PN 分页边界（1.6.177）

`research_bilibili_dynamic_pn_boundary.py` 用公开 `nav` 的 WBI mixin 对动态 `411665573`（`oid=411665573`、评论类型 11）发送 20 次公开 `x/v2/reply/wbi/main` 请求：`mode=0/1/2/3` × `pagination_str={"type":1,"direction":1,"data":{"pn":1/2/3/5/10}}`。没有登录、Cookie、令牌或浏览器 profile，没有解验证码，没有换出口或身份。

所有请求 HTTP 200、`code=0`；`mode=0` 第一页 20 条根评，其余页返回同样的 20 个 ID，`mode=3` 的 20 条也全部重复，`mode=1/2` 为空。20 次请求合计只有 **20 个唯一根评 ID**，没有因 PN 参数打开新的匿名窗口；这与此前 `/x/v2/reply/main` 的 `is_end=true` 和旧版 `pn` 参数 `-400` 回执一致。`comment_count_hint` 仍是服务提示，不代表覆盖数。

原始逐页响应和 SHA-256 保存在 `assets/live-receipts-1.6.177/bilibili-dynamic-pn-boundary/`。所有结果 `complete=false`。

