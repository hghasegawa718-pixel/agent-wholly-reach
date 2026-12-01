# Nitter 时间线公开窗口（1.6.243）

固定出口 `http://127.0.0.1:7890`，不登录、不读取 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份；所有读数 `complete=false`。

搜索 RSS 对 `from:Apple` 等账号持续 404，因此改走同一公开镜像的另一条路由：`/<handle>/rss` 时间线。刷新后的 capability readiness 显示 6 个 timeline 主机、3 个 search 主机新鲜。20 个账号时间线回执中，Apple、Baidu、ByteDance、Tencent 是 404，TheVerge 是 RATE_LIMITED；其余账号读到 243 条唯一状态，其中 100 条不在此前 1695 条搜索并集中。Reuters、AP、TechCrunch、Wired 各贡献 20、20、20、17 条新状态；SAP 时间线 14 条与已有搜索回执完全重合。

新增离线合并适配器 `scripts/research_nitter_timeline_union_1643.py`：只读已保存的搜索并集和时间线回执，按 id 去重并保留来源；不发网络请求。28 份搜索回执加 20 份时间线回执合并为 1795 条状态。镜像公开窗口不是账号全量时间线，404 和限流也保留为边界。

## 回执

- `assets/live-receipts-1.6.243/nitter-readiness/result.json` SHA-256 `559e85bf6d4afca2cbff79879055a50a1cdf38225470694be43c564936c3be39`
- `assets/live-receipts-1.6.243/nitter-timeline-reuters/result.json` SHA-256 `4ba0a19b57db36a03ba72972ae9edbcd95c684679a111e83299cece01d5c8469`
- `assets/live-receipts-1.6.243/nitter-timeline-AP/result.json` SHA-256 `fb7bf15bf4ba6ae5927d5e332bbfb851ec40f15d534b608d8eee35faff5af13a`
- `assets/live-receipts-1.6.243/nitter-timeline-Wired/result.json` SHA-256 `d115b726898115c35fa19de19c471d9741a666ef4d39fc722f3b1d39036a046b`
- `assets/live-receipts-1.6.243/nitter-timeline-TheVerge/result.json` SHA-256 `89abe748ffbe7d2131312db681ab6509d55193c7e7305e20fcbd931d15f1ebe6`
- `assets/live-receipts-1.6.243/nitter-timeline-apple/result.json` SHA-256 `aeb849a7ae14ee0fd7d9fb1612342cb2c65c00452f34323fcb193a3238929f88`
- `assets/live-receipts-1.6.243/nitter-timeline-union/nitter-timeline-union.json` SHA-256 `c6eac4c6fa925708cda2c7e1beabb65f51452c4f2a024bf1c38980c4cb9af041`
- `scripts/research_nitter_timeline_union_1643.py` SHA-256 `98957b94e7562870a9031ce7b17bda0bf8d68dd77ff30b02dd7c9f2020ebefc2`
