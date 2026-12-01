# 1.6.287 TikTok 游标粒度与排序参数边界

此前匿名并集为 2628 根 + 182 回复 = 2810 节点，提示在 2770–2950 间波动。本版测试两个此前未覆盖的匿名参数方向，目标都是确认能否越过既有窗口，而不是把提示数当覆盖证明。

## 游标粒度 stride=1

`scripts/research_tiktok_signed_comments.py --stride 1 --max-cursor 2900 --max-comment-pages 60` 对视频 `7304809083817774382` 读到 107 根 + 55 回复，提示 2947。回执：`assets/live-receipts-1.6.287/tiktok-stride1b/result.json`，SHA-256 `26a615c0930f03a39f3fe6e3e234d8c7eedb26f3dd2fa8d2588850d3b419cba6`。把这批结果与 1.6.235/1.6.237/1.6.277 三次回执合并，并集仍为 2628 根 + 182 回复 = 2810 节点，新增 0。回执：`assets/live-receipts-1.6.287/tiktok-union-stride1/tiktok-comment-union-result.json`。

## 排序参数 sort_type

新增 `scripts/research_tiktok_sort_variants.py`，直接调用已封装的 vendored 签名 API，对同一视频固定 sg 出口分别传 `sort_type=0/1/2`，各读 8 页。三种取值都返回 237 条、237 个唯一 ID，ID 集合逐项相同，提示同为 2947；服务端忽略该参数，没有产生 B站/微博式的双排序增益。回执：`assets/live-receipts-1.6.287/tiktok-sort-variants2/tiktok-sort-variants-result.json`，SHA-256 `71b288b9841558fa2b7183a69a3af5574e80539e71b8dcefd339f8d2abb816f9`。

## 结论

游标粒度和排序参数都不能越过匿名窗口；此前 2810 节点并集仍是当前可达上限。结果保持 `complete=false`，提示数只作线索。固定出口，不登录、不读 Cookie/令牌/profile、不绕验证码、不轮换身份、无自动重试。