# 大众点评与京东公开媒体读取（1.6.230）

现有强制媒体读取器在榜单 HTML 和商品页 JSON 回执中发现公开图片和视频 URL。大众点评榜单回执取到 4 张图片：2026 必吃榜 10 周年主视觉和三张“收录 N 年”徽标。京东商品页回执取到 3 段约 82 秒视频与 1 张近空白占位图；视频均含 AAC 音轨，已抽帧、生成 contact sheet，并单独跑本地 ASR。三段视频画面基本相同，显示高粱/粮堆、白墙绿门老宅院及中文字幕‘酿造的人 顺天而行’、‘当历史的余音在当下回响’。ASR 输出多为音乐标记或不可靠英文，不能作为口播事实。

逐图与逐视频描述、URL 和 SHA-256 见 `assets/live-receipts-1.6.230/commerce-images-16230/semantic-observation.json`。媒体发现结果 SHA-256：`4af132239cd5c18c51fd7eeebb392be4722fad0a8cc4c0e55386cb408a90b33b`、`239f61b957e664b19b9dc4b85141e5b7b261e3c5ed949cf284e123cf3348c1b1`。

## 边界

- 4 张点评图和 4 个京东媒体是两份回执的有界样本，不是完整榜单、商品图集或评论图。
- 京东三段视频很可能为同一广告的不同码率版本；不把它们当成三段独立内容。
- 占位图没有可读信息，作为无信息样本保留，不据此推断商品内容。
- 不登录、不读 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份、不做付费调用；`complete=false`。

## 用法

```text
python scripts/research_media_discovery_enforce.py --receipts-dir <receipt-dir> --output-dir <out> --proxy http://127.0.0.1:7890 --max-items 4
```
