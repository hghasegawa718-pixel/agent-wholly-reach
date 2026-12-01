# Nitter 单帖状态页与回复（1.6.246）

固定出口 `http://127.0.0.1:7890`，不登录、不读取 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份；所有读数 `complete=false`。

公开镜像的单帖状态页不仅含主帖，也含站点自己公开的回复列表。选 6 个已在并集里的公开帖子做状态页读取：SpaceX 124 条、Tesla 405 条、huggingface 46 条、NATO 24 条、CERN 2 条、AnthropicAI 330 条状态，其中合计 925 条不在上一版 5028 条并集中，并集升到 5953 条。所有状态页都以 END_OF_PUBLIC_WINDOW 结束，没有把公开窗口当全量回复树；CERN 只有 2 条也如实保留。

新增离线适配器 `scripts/research_nitter_thread_union_1646.py`：在时间线并集适配器基础上接受 `mode=status` 的回执，记录 post_id，并把回复来源标为 `nitter_status_page`；只读已保存回执，不发网络请求。

## 回执

- `assets/live-receipts-1.6.246/nitter-thread-union-1646/nitter-timeline-union.json` SHA-256 `cf831ae680c0e35bc92c4978f1c485add2f2b0d853d68f13a16d5dc994fc39d7`
- `assets/live-receipts-1.6.246/nitter-status-spacex/result.json` SHA-256 `674cc9441c171a4b6c90fbf28e0f945dd1d7d5cd95f7c219604f15dc35cc5abb`
- `assets/live-receipts-1.6.246/nitter-status-Tesla/result.json` SHA-256 `766e978c9486cf8fcad0f95f8835158460c298f31dcc0d526f026c02ba93ebdc`
- `assets/live-receipts-1.6.246/nitter-status-huggingface/result.json` SHA-256 `19b67bad31a3d34323f120413f5d33df09db026c9ad8f1b0c6e782327420c557`
- `assets/live-receipts-1.6.246/nitter-status-NATO/result.json` SHA-256 `abf7e830addd66f50e35ee37394c74f23026da737e2a5e64de29bbb80f4f8491`
- `assets/live-receipts-1.6.246/nitter-status-CERN/result.json` SHA-256 `1378e968d6013eb913f7b2018bf92cabc9da0b41b9cf52a4ace09856d9b95f7e`
- `assets/live-receipts-1.6.246/nitter-status-AnthropicAI/result.json` SHA-256 `ceefa4a66819222f297c6c6b936316be595f6cd9de7430000b29c284a4563a83`
- `scripts/research_nitter_thread_union_1646.py` SHA-256 `8f5fece612ed5a26b537142dd37b6151f7dd7ea2674c8afd13047272227517a5`
