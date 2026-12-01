# 1.6.353 B站动态评论匿名窗口边界（全方法关卡 + 参数/端点补测）

本项继续处理动态 `1256741885056122905`（oid `411665573`，`type=11`）。页面提示 `all_count=2125`，上一版匿名 WBI 游标走到 107 页、`is_end=true`，得到 1783 个唯一 ID。本轮先跑满 Scrapling 26 方法必试关卡，再对未覆盖的参数与端点维度做 20 组补测，结论仍是匿名边界。

## 必试关卡

脚本 `scripts/research_scrapling_gate.py`，输出回执 `assets/live-receipts-1.6.353/bilibili-dynamic-gate-1785/gate-scrapling-gate-manifest.json`：`gate_passed=true`、`method_count=26`、`missing_methods=[]`。浏览器网络记录抓到了本站评论页自己发起的 `x/v2/reply/wbi/main?oid=411665573&type=11`，说明关卡确实触达评论接口。`browser_save_state` / `browser_load_state` 按匿名策略固定跳过。

## 补测维度

`scripts/research_bilibili_dynamic_route_probe.py` 在同一动态上实测 20 组，原始响应逐份保存在回执目录并在 `manifest.json` 记 SHA-256：

- `mode=0/1/2/3`：服务端 `support_mode=[2,3]`；`mode=0` 与 `3` 都返回 20 条同集合，`mode=1/2` 返回 0 条。原先没试的 `mode=0/1` 不能扩窗。
- `plat=0/2`：仍为 20 条同集合。
- `pagination_str` 显式结构：`{"type":1,"direction":1|2,"data":{"pn":1|100}}` 与 `{"type":3,"direction":1|2,"Data":{"cursor":0}}` 都被服务端按自己的游标处理，没有反向分页或跳页效果。
- `seek_rpid`：用窗口内首条和末条 rpid 跳转，仍返回首屏同集合。
- 其他端点：`/x/v2/reply` 按 `sort=2` 只回 3 条、`sort=0` 回 0 条；`/x/v2/reply/main` 带移动端参数仍 `code=-352`；`/x/v2/reply/hot` 回 0 条、`/x/v2/reply/wbi/hot` 404；`subject/description` 与 `interaction-status` 不提供评论列表（后者 `code=-101`）。

## 差额到底是什么

重新统计 1.6.267 的 107 页原始响应：1782 个根评论全部 `state=0`，嵌套子回复只有 1 条，所有根的 `rcount` 合计为 1。因此 `2125 - 1783 = 342` 不是漏抓的子回复，而是平台计入提示数但没有匿名返回的隐藏/删除状态。公开资料也明确说明 B站存在评论数虚标和隐藏/删除，《bilibili-API-collect》旧文档列出的 `state=17`（作者可见）与 `state=1`（删除）与这个现象一致；本轮不推断这 342 条的具体正文，也不伪造覆盖。

## 图片信息

补测脚本把动态配图按公网 URL 实际下载并保存 SHA-256（`dynamic-media-1.webp`，9870 字节）。画面可读文字为「性能 看得见」「一加 SUPERVOOC 67W 口袋充 / 超级闪充屏显移动电源 10000」「67W MAX」「一加 16 性能之上 解锁更强」「10月12日 19:00 新品发布」，与页面文本一致。本动态没有视频，未做视频音轨/字幕读取。

## 边界

- `boundary_confirmed=true`、`complete=false`。2125 只作覆盖线索；1783 是本项实际可匿名读到的唯一 ID 数。
- 不登录、不读 Cookie/令牌/profile、不绕验证码、不轮换身份、不付费调用；所有补测都是公开参数或公开端点，零自动重试。
- 隐藏/删除状态、私密内容和登录后关注流仍不在匿名范围；后续若出现新的匿名公开端点才重开本项。
