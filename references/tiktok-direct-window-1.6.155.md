# TikTok 站内公开评论窗口独立路线（1.6.155）

`scripts/research_tiktok_direct_window.py --video-id <数字ID> --output-dir <目录> [--proxy http://host:port]` 直接请求 `www.tiktok.com/api/comment/list/`，不经过 TikWM 镜像，也不使用账号、Cookie、令牌或浏览器 profile。它用完整浏览器请求头与公开 `aid=1988` 参数翻页；`has_more=false` 只作为提示，遇到空批次或游标停住才结束。短暂网络超时可重试两次，不重试验证码或身份挑战。

## 线上实测

2026-11-21，`http://127.0.0.1:7890` 出口，视频 `7304809083817774382`：

- 56 页读到 **2419 条唯一根评**，站点提示 2750；停止原因是空批次。结果回执 `assets/live-receipts-1.6.155/tiktok-direct-window/tiktok-direct-window-result.json`，SHA-256 由发布验收记录绑定。
- 同一视频在 2026-11-19 经 TikWM 镜像也读到 2419 根评与 177 回复；两条独立匿名路线在根评上得到相同窗口，不能据此声称 2750 全量。
- 单次请求中 `has_more=false` 但 `cursor` 仍前进的情况出现过；若只看该字段会过早停在 455 条，因此适配器以空批次和游标停滞为准。

## 边界

- 评论、回复仍是公开匿名窗口，样本 `complete=false`；提示数不作为覆盖证明。
- 出口地区决定可达性；印度出口会跳封禁页，固定匿名代理只是出口选择，不轮换身份。
- 原始页 JSON 只哈希，不打包；子回复不在此适配器范围内，可继续使用 `research_tiktok_comments.py --include-replies`。
