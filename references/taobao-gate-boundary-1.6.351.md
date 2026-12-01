# 淘宝评价与问大家：全方法关卡后的新鲜边界（1.6.351）

商品 `674682735129` 按 [必试关卡](scrapling-mandatory-gate-1.6.346.md) 重跑，26 个方法均有状态，`gate_passed=true`。

- 商品页的匿名导航最终落到 `login.taobao.com/havanaone/login/login.htm`，Spider 种子只能读到约 5,365 字节的登录跳转壳。
- 关卡没有取得评价、问大家、追评、反应或评论媒体；零条正文。
- 本轮同时给关卡增加 `--mcp-timeout`，慢站可显式缩短单次 MCP 调用上限，不改变“每个方法必须留状态”的规则。

结论：`boundary_confirmed=true`、`complete=false`。搜索摘要和商品元数据不能当作评价原文。回执：`assets/live-receipts-1.6.351/taobao-gate-1783/manifest.json`。
