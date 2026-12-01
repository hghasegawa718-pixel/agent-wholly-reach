# 高回复公开帖状态页（1.6.247）

固定出口 `http://127.0.0.1:7890`，不登录、不读取 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份；所有读数 `complete=false`。

从上一轮并集的公开帖里按页面显示回复数挑出 8 个高回复帖（此前未做过状态页读取），继续用 Nitter 状态页读取主帖与公开回复。每帖 10–11 页，读到 336–392 条状态节点；合计为 5953 条并集新增 2990 条唯一 ID，并集升到 8943 条。所有状态页以 END_OF_PUBLIC_WINDOW 结束，显示回复数只用于挑帖，不代表已读全量。

复用 `scripts/research_nitter_thread_union_1646.py` 离线合并，不发新的网络请求。

## 回执

- `assets/live-receipts-1.6.247/nitter-thread-union-1647/nitter-timeline-union.json` SHA-256 `ba21d3b14f7d9f231f122857614a119516efe3176156caa5516fc19c4b1f7960`
- `assets/live-receipts-1.6.247/nitter-status-2110913107094606330/result.json` SHA-256 `4abae52f1765db42377689c2e5a58966d95b2a7ba117548040f4809d77fd029d`
- `assets/live-receipts-1.6.247/nitter-status-2110913438293647789/result.json` SHA-256 `13eaebd2dbf7b113133d96735f997439fbd910dc76c0acc987a07d0c6c38ca3b`
- `assets/live-receipts-1.6.247/nitter-status-2065597531644743999/result.json` SHA-256 `55bf520a5073941dcb0d8645a41d2ec0b9d44cd050b5fe9ebc9d574ac76d393c`
- `assets/live-receipts-1.6.247/nitter-status-2098773920774074715/result.json` SHA-256 `c891a3ff7bc9dd1dd9f03529ebac24290514ae6908adc11e7bd8060b82c491a9`
- `assets/live-receipts-1.6.247/nitter-status-2110711574121857208/result.json` SHA-256 `43b63d00e38417839540b124a3fce810e277ba788dafc3e219fd0ddba3ead75c`
- `assets/live-receipts-1.6.247/nitter-status-2121715216597827756/result.json` SHA-256 `aca2870874bb32603a64cca912c2059223b5436fb2891a47383950682a8d267f`
- `assets/live-receipts-1.6.247/nitter-status-2114773600574279837/result.json` SHA-256 `0b3eba63db05eefd26e0f6dc1cb254c8baea2fa34a4fcfbb06e23274d7002c20`
- `assets/live-receipts-1.6.247/nitter-status-2064394146916229443/result.json` SHA-256 `3107e3f543dc053c46ff8d3124568a8e69432286fa9c0ab9a59835a2e3f0f13f`
