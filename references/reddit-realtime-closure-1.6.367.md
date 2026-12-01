# 1.6.367 Reddit 账本帖子评论闭合

账本 `reddit_realtime_tree` 的帖子是 `https://www.reddit.com/r/nasa/comments/1wvzqhx/`（实际 permalink 在 `u/nasa`）。本轮用 Arctic Shift 公开归档的时间窗口适配器取得匿名闭合，并把直接 JSON 的拒绝状态一并留证。

## 实测结果

- `research_reddit_arctic_window.py` 对 `1wvzqhx` 双向窗口读取：asc/desc 各 3 页，全部 HTTP 200、0 失败页；读到 2 条唯一根评论（`pdg9b6k`、`pdhl8n1`），两个方向都因 `stagnant` 停止。
- 帖子元数据 `/api/posts/ids?ids=1wvzqhx` 独立提示 `num_comments=2`。唯一评论数达到提示数，适配器输出 **`complete=true`**，并记录 `complete_basis`。回执 `reddit-arctic-window-result.json`，SHA-256 `db7ea670f6d00a097a326c300b7da3d659c39d75f59301a233c9c55eaa3f5bd7`；原始窗口页在 `raw_pages/`。
- 帖子元数据原件 SHA-256 `44e9fed62ab820268859b2b5edede3ebd56ebe7072e452e20ea44633c7ab5c53`，与 1.6.227 的视频媒体回执所用元数据一致。
- Reddit 官方公开 JSON 本轮仍返回 403 `network policy`，没有把失败写成成功。回执 `direct-json-403.html`，SHA-256 `2bc4d815fe57a088880d84f20c7fbc6454a4fcd48303b1c3e0ea05c037e54d71`。
- 该帖是视频帖。视频文件、DASH 音轨、9 帧、contact sheet、ASR 与语义观察已在 1.6.227 实际取得并审读，见 `references/reddit-video-media-1.6.227.md` 和 `assets/live-receipts-1.6.227/reddit-video-adapter-1228b/`。本轮评论闭合不依赖对画面内容的推断。
- 1.6.364 的 78 方法 Scrapling 全方法门控已覆盖该账本项，`gate_passed=true`、`missing_methods=[]`。

## 判定与范围

`complete=true` 指这个具体帖子在匿名 Arctic Shift 公开归档快照中的评论语料已按站点自身提示数闭合，且没有失败页、双向窗口均已停滞。它不表示 Reddit 官方实时 `.json` 已可用，也不表示所有子版块、所有时间点的评论都能匿名全量取得。删除、未归档或站点登录态内容仍不在范围。

全程不登录、不读用户 Cookie/令牌/浏览器 profile，不绕验证码、不轮换身份、不调用付费接口。代理仅作为调用方提供的匿名出口，端点未写入回执。
