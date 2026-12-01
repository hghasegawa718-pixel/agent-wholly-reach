# 1.6.368 B站视频评论匿名窗口与媒体读取

账本 `bilibili_video_comments` 的帖子 `av117629809328977`（BV1izsg6XELY）本轮重新实测。旧的 376/378 读数对应较早提示；当前公开 `all_count` 已变为 434，不能直接拿旧比例比较。

## 评论实测

- `research_bilibili_wbi_typed_comments.py` 以 `--modes 0,1,2,3,4,5 --max-pages 20 --page-size 49 --child-pages 50` 读取：模式 0/1/2/3 都收敛到同一批 **188 个根评**，模式 4/5 返回 `-400`；子评读取 121 个根的子页，得到 238 条子评，合计 **426/434 节点**，`complete=false`。回执 `bili-typed-allmodes-1825/bilibili-wbi-typed-result.json`，SHA-256 `4b92de48007a3ef9c9a3e8af173b75108c91a6a590dbaa2f9f17f017db78c7fa`。
- 独立 `research_bilibili_union_tree.py` 得到同样 188 根、238 子、426 节点，提示 434，覆盖率 98.16%。回执 `bili-union-tree-1824/bilibili-union-tree-result.json`，SHA-256 `9d17319ab9eb54b8ec2c522f2c7e0951a8baa29111fda9db96eaacc34a77df90`。
- 20 组 `web_location` × `plat` 变体（1315875/1315873/0/1/333333 × 无/0/1/2）首屏均无新增根评 ID。回执 `bili-wbi-param-variants-1826/result-fixed.json`，SHA-256 `535a03599c4c5c5ca911a358afb90228de9569248f0d9f75130b0a217fc85b84`。
- 旧非 WBI `/x/v2/reply/main` 本轮四种模式都返回 `-352` 风控，不再提供第二条根评窗口。回执 `bili-main-deep-1820/bilibili-main-roots-result.json`，SHA-256 `49ff8ceddcd32382c62d4ba7bbb3f85b1c39c8bf5fd31275a2e52d92bb5c3d80`。

## 视频媒体读取

按要求实际下载视频并读取媒体信息：yt-dlp 取得 360p MP4，`status=downloaded`；随后抽 9 帧、contact sheet、AAC 音轨、ASR 与元数据。回执 `bili-video-media-1827/ytdlp-result.json` SHA-256 `9a588c4c53e39b9be2afda8e892eb9bb9faeddb5cb7ee68470065498b3f74c56`；`bili-video-read-1828/media-full-read-result.json` SHA-256 `7df941323dde1b0d4e6e4c6dae8aa9cb77c7c31ace89377c048a2cd83016033a`。contact sheet SHA-256 `c39b79f53b380d6bbc84ee5a45506402cc5641a2314c99601c6e65b5e7eb2668`，研究模型已直接查看：画面是戴眼镜的年轻人在室内对镜头的讲话视频，带中文字幕；音轨与 ASR 文件保留，但 ASR 文本质量较差，不作为事实依据。

## 判定

`boundary_confirmed=true`，`complete=false`。426 个节点是匿名公开 WBI 窗口；剩余 8 个节点不在当前匿名可达范围。没有读取用户 Cookie、令牌、浏览器 profile，没有解题、轮换身份或付费调用。代理仅作为调用方提供的匿名出口，端点在回执中已替换为 `http://127.0.0.1:7890`。
