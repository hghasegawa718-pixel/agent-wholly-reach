# X 高回复状态页第二批（1.6.256）

固定出口 `http://127.0.0.1:7890`，不登录、不读取 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份；所有读数 `complete=false`。

从上一轮 8943 条并集里按页面显示回复数挑出另外 8 个尚未读过状态页的公开帖，经 Nitter 状态页读取主帖与可见回复。每帖 10–11 页、357–395 个状态节点；合计为并集新增 3047 条唯一 ID，达到 11990 条。所有状态页以 END_OF_PUBLIC_WINDOW 结束；显示的回复数只用于挑帖，不代表已读全量树。

复用 `scripts/research_nitter_thread_union_1646.py` 离线合并，不发新的网络请求。

## 回执

- `assets/live-receipts-1.6.256/nitter-thread-union-1656/nitter-timeline-union.json` SHA-256 `bb527ebba675cab66749f9eaec22689bcab64340a2613be749bfa3dcb1d9f5cd`
- `assets/live-receipts-1.6.256/nitter-status-2110788059008819215/result.json` SHA-256 `d15e07abb37f00f3cfd8f21a590c80f2ecd6e630e59dfc50929d2a0af4a06a74`
- `assets/live-receipts-1.6.256/nitter-status-2044785261393977612/result.json` SHA-256 `e47ef7df292676925658a203e41b852622bb5454a26b73f78e79563d09a2ced6`
- `assets/live-receipts-1.6.256/nitter-status-2052060691893227611/result.json` SHA-256 `19d6ee542094016afabf1a6454ad6ad090f2c20471d22f86e389b77197f159ac`
- `assets/live-receipts-1.6.256/nitter-status-2110222071229989249/result.json` SHA-256 `e37c19c16d0cc705038baa76e949bba725c7f68143e3a522e75ee274e06bd5a4`
- `assets/live-receipts-1.6.256/nitter-status-2110926164306931860/result.json` SHA-256 `2a32b617b44550c2b345cce8c0bee4e35e666535b3022e91569e4340cf7baac3`
- `assets/live-receipts-1.6.256/nitter-status-2072402636813607381/result.json` SHA-256 `8a5f8018750bfcd102a67c1458433af3b2484a3cfca2516159e34f546b3e70a8`
- `assets/live-receipts-1.6.256/nitter-status-2072106151890809341/result.json` SHA-256 `4eab8cfc7bfcab3efe6b5ac006ff21ef5e80dd216c4e61d26d4430ec3eccd520`
- `assets/live-receipts-1.6.256/nitter-status-2094818411066904731/result.json` SHA-256 `731d60760fb00d1cd2dd8d34bcfa3a08623f24b2c49949f4145a3e0cd94ce84c`
