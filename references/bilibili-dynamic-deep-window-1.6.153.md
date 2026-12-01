# B站动态深游标匿名窗口（1.6.153）

`scripts/research_bilibili_dynamic_reply_tree.py --dynamic-id <opus或dynamic链接/ID> --deep [--proxy http://host:port] --output-dir <目录>` 把此前默认的根评窗口从 20 页、页大小 20 提高到 90 页、页大小 30，并把有回复提示的根评预算提高到 300。`--proxy` 只接受无凭据的 `http(s)://host:port`，作为固定匿名出口使用；不读取 Cookie、令牌或浏览器 profile，不解验证码，不轮换身份。显式给出的预算参数不会被 `--deep` 覆盖。

## 线上实测

目标公开动态 `1256741885056122905`（opus），解析出 `oid=411665573`、`comment_type=11`，站点提示 2125 条评论。2026-11-21 匿名请求，结果见 `assets/live-receipts-1.6.153/bilibili-dynamic-deep/bilibili-dynamic-reply-tree-result.json`，SHA-256 `a2d2876f7b653f1a4c3167f9da4e5c9158bb770d8ab135e8cb76d12edda879fb`。

- 两种排序各 71 次根评请求，共 142 个根评回执；页大小 30，跟随公开 `next` 游标直到 `is_end=true`。
- 匿名并集读到 1782 个唯一根评，加上 1 条子回复，合计 1783 个节点、1 条父子边；`mode=2` 与 `mode=3` 在这个动态上的唯一根评集合相同。
- 此前默认预算（20 页、页大小 20）在同一动态上只读到 316 个根评；深游标把匿名窗口从 316 提高到 1782。
- 子回复端点 `x/v2/reply/reply?type=11&root=<rpid>` 匿名可用，但该动态只有 1 个根评带 `rcount>0`，因此子回复样本只有 1 条。
- 直连出口在深跑前返回 HTTP 412；使用用户已有的普通匿名代理 `http://127.0.0.1:7890` 后请求正常。代理地址只作为回执中的布尔标记 `proxy_used`，不保存凭据。

## 边界

- 站点提示 2125，实际匿名窗口 1783；差额不解释为隐藏、删除或登录专属内容，`complete=false`。
- `is_end=true` 只表示当前匿名游标结束；`all_count` 是线索而非覆盖证明。
- 不请求登录关注流，不读取登录态，不绕过验证页；深跑遇到 412 时保留失败状态，不自动重试或换身份。
