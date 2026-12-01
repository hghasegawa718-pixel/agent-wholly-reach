# Nitter HTML 时间线扩展批次（1.6.245）

固定出口 `http://127.0.0.1:7890`，不登录、不读取 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份；所有读数 `complete=false`。

在 `nitter.mie.foundation` 上继续对公开账号做 HTML 时间线分页。SpaceX、Tesla、AnthropicAI、huggingface、CERN、NATO 各 15 页读到 296、297、220、300、288、295 条唯一状态，其中合计 1610 条不在上一版 3418 条并集里，并集升到 5028 条。`deepmind` 返回 HTTP_ERROR，`WorldBank` 返回 NO_PUBLIC_ITEMS，都保留为边界；PAGE_LIMIT 只说明本轮 15 页窗口结束，不代表账号全量。

另外试了 HTML 搜索分页 `from:OpenAI`：2 页 26 条状态，与现有并集完全重合，随后 NO_PUBLIC_ITEMS；这条路由本轮没有新增，作为阴性证据保留，没有写成突破。

复用上一版通用离线适配器合并已保存回执，不发新的网络请求。

## 回执

- `assets/live-receipts-1.6.245/nitter-html-union-1645/nitter-timeline-union.json` SHA-256 `c9ed056d04b4d862f2e3c89fbfd8d03a7e8b1d1c000667a0ccb38e8afe0996d7`
- `assets/live-receipts-1.6.245/nitter-timeline-html-SpaceX/result.json` SHA-256 `ae2af64b13e60dd399e02fd0be664fcd2493f3e02a342fcdb2fcb0eccde308f9`
- `assets/live-receipts-1.6.245/nitter-timeline-html-Tesla/result.json` SHA-256 `64c928a71e03bfaef73663cf13057469fafb98946ffc563f9e08bfa564cb64d6`
- `assets/live-receipts-1.6.245/nitter-timeline-html-AnthropicAI/result.json` SHA-256 `7f04dc94c532856c0bfa751a30103a937554ce825a03adb01cd1ecba74688008`
- `assets/live-receipts-1.6.245/nitter-timeline-html-huggingface/result.json` SHA-256 `985e5d8ea5669cfb0f894755af83db8ff4b902a8d7d06bdc94b879a99a893af3`
- `assets/live-receipts-1.6.245/nitter-timeline-html-CERN/result.json` SHA-256 `b8ed8d48ea84533a2ae2cabc1e7b9106cbb8f471301d302c6e86fd4596b39b38`
- `assets/live-receipts-1.6.245/nitter-timeline-html-NATO/result.json` SHA-256 `ccd5eb00b558fab7e1f544a561c2058695755dec8bcbb6fe2a9039611fff06d1`
- `assets/live-receipts-1.6.245/nitter-timeline-html-deepmind/result.json` SHA-256 `1c86b49ad74f904065eda85c2a23dce0b80f4393133a00e82d19a9344a544539`
- `assets/live-receipts-1.6.245/nitter-timeline-html-WorldBank/result.json` SHA-256 `27cfad98b72a9894b3ebf94a9b5839280d85c3261112e9ee65736caf4fb11890`
- `assets/live-receipts-1.6.245/nitter-search-html-openai/result.json` SHA-256 `5935f7bebafc073a00d3f0b40c32b5bacc0d4e77b8675abe64baaa2b55e8f26b`
