# 1.6.358 匿名出口恢复：Tumblr / YouTube / X / Reddit

本轮复查用户指出的四个直连失败目标。直连下 Tumblr、Reddit、YouTube 请求超时，X 的 DNS 解析失败；调用者提供的本机代理 `<本机匿名出口>` 是普通出口配置，只探测可用性，不读取 Cookie、令牌、浏览器 profile，不绕验证码，不轮换身份。代理端点只记录 SHA-256，不写入回执。

## 路由实测

`scripts/research_public_egress_route.py` 对每个 URL 分别测直连与代理，只保存状态、字节数、延迟和响应哈希：

- Tumblr 规范帖子：直连 null，代理 200，选 `proxy`。
- YouTube 公开视频页：直连 null，代理 200，选 `proxy`。
- X 公开主页：直连 DNS 失败，代理 200，选 `proxy`。
- Reddit 主站 `www.reddit.com/r/technology/`：直连 null，代理 403，选 `none`。
- Reddit 归档 `api.pullpush.io`：直连 200，代理 200，选 `direct`。

四个目标的 Scrapling 全方法关卡都在代理下通过：`gate_passed=true`、`missing_methods=[]`。完整 140 个文件的哈希清单在 `assets/live-receipts-1.6.358/public-egress-recovery-1790/manifest.json`。

## 实际内容读取

- X：`research_x_public.py --mode timeline --handle OnePlus --proxy ...` 返回 19 条真实公开时间线条目。
- Tumblr：`research_tumblr_post_media.py --proxy ...` 读到 8 张图片；已生成并直接查看 contact sheet，画面是 Tumblr 官方帖的 Tumblr 标志、动画截图、盆栽插画和 Tumblr Live 宣传图。
- YouTube：`research_youtube_comments_api.py --proxy ...` 读到 20 条评论；`research_media_full_read.py --proxy ...` 实际下载视频，读取 4 帧、AAC 音轨和 4 条字幕轨，contact sheet 已直接查看，画面是 Rick Astley 的《Never Gonna Give You Up》MV。
- Reddit：`research_reddit_archive.py --proxy ...` 从 PullPush 公开归档读到 42 条评论、16 个根，最大深度 6。

## 使用规则

遇到直连超时或 DNS 失败时，先运行 `research_public_egress_route.py --url <URL> --proxy <本机匿名出口>`。只有 `selected_route=proxy` 时才把同一个 `--proxy` 传给平台适配器；`selected_route=none` 时记录边界，不尝试绕过。Reddit 主站在本出口仍不可读，归档路线不是主站替代证据。

这项修复只证明当前网络状态下的匿名出口可用性，不代表平台完整覆盖；登录态、受保护内容和完整回复树仍不在范围。

