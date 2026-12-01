# X 匿名检索：XCrap 免密钥公开接口（1.6.233）

用户明确撤回登录/Cookie 授权后，X 的公开搜索、单帖、线程、回复与主页时间线仍有可行的匿名路线。XCrap 公开文档声明无需密钥、无需登录、按 IP 限流；本轮只用普通 HTTPS GET，不读取 Cookie、令牌或浏览器 profile，不绕验证码，不轮换身份。

## 适配器

`scripts/research_x_xcrap.py` 一次只发一个请求，保存原始字节 `api-response.json`，另外写 `x-xcrap-<mode>-result.json`：

```text
python scripts/research_x_xcrap.py --mode search --query "人工智能" --output-dir <receipt-dir>
python scripts/research_x_xcrap.py --mode replies --url https://x.com/NASA/status/<id> --output-dir <receipt-dir>
python scripts/research_x_xcrap.py --mode user_tweets --handle NASA --output-dir <receipt-dir>
python scripts/research_x_xcrap.py --mode thread --url https://x.com/NASA/status/<id> --output-dir <receipt-dir>
```

模式：`search`（q、feed、since/until、cursor）、`replies`（url、sort）、`tweet`、`thread`（max_tweets）、`user_tweets`（handle、count）。接口限制写在公开 OpenAPI 中：search 10 次/15 分钟，replies、thread、user_tweets 各 15 次/分钟，media/download 20 次/分钟。适配器零自动重试；遇到限流停止并记录。

## 实测结果

| 路线 | 结果 | 原始回执 SHA-256 |
| --- | --- | --- |
| `search q=人工智能 feed=latest` | 20 条真实中文帖，含时间、作者、指标 | `eeb7b7681d6edc4854619d883c2d16e8ffd1616eb883da458a4e7b6fddcbf44b` |
| `search q=from:NASA filter:media` | 20 条，含视频和缩略图 | `7a2c23bb540b68deb028855d3850e55c7acfac49beeb3eb31643f43f9e190469` |
| 同查询 `cursor` 第二页 | 0 条；本轮游标翻页未取得新数据 | `83ecdfafe8e9845f1b4e29439a313f31b883f53e3362da85618a34fb860f92f4` |
| `replies` NASA 单帖 | 31 条直接回复 | `58d57b762b266a22e9226820c84b0a5758a08b1ccddf816b14b4a9b30d3e3144` |
| `user_tweets handle=NASA` | 20 条时间线样本 | `2d9dc0870ef0fd5adc6b4211febc3afa4ec21c1dd9f91fc0b250e3feec883bc2` |
| `thread` / `tweet` / `media` | 分别返回 5 条线程、单帖和媒体清单 | `e9dfc7d56277ac71c9e1f1bb5132ae6eb10e84d9c0e11646e8087207cee0e4d0` / `9fd5d2e2679fc40c567302294d8a4cd70fe4fa994110feee4b0cec042727cffe` / `ba96cce8b04791e7afb94f1d12ce199c61dd1cac3dc7d918231310830273b417` |

中文查询 `lang:zh AI min_faves:50` 返回 0 条，改查 `人工智能` 得到 20 条，说明 FxTwitter 中文精确查询 404 之后有了可用的中文搜索回退。游标第二页为空，不能据第一页的 `next_cursor` 声称取得全量。

## 视频必须实际下载并查看

`video.twimg.com` 直连在本机连接重置；XCrap 的免密钥媒体代理返回 200、28,083,412 字节 MP4。ffprobe 记录 H.264 1920×1080、AAC 音轨、100.76 秒；抽 5 帧由模型直接查看。画面依次是：银河背景与 Voyager 1 Light-Day 字幕、Caltech 前的夜间活动、Across cities / Across oceans / One world 字幕和探测器图、NASA 标志。音轨存在但本回执未做 ASR。观察与哈希见 `assets/live-receipts-1.6.233/xcrap-media-observation-16233.json`，视频 SHA-256 `aa27be1483ec27391328cbcfd2d91397d629747e479e6131faef29f8fd739918`，联系表 SHA-256 `13b4b4432f010cfb5f459c31ecec3b09038fc60b9acaef5c43a3180504bf73cb`。

## 另一个候选的付费边界

UnifAPI 网页声称免登录搜索，但其脚本/代理端点返回 HTTP 402，明确把免费查询限制在访客页面、把 Agent 路线导向 OAuth 付费 MCP；本轮没有登录或付费。回执 `assets/live-receipts-1.6.233/unifapi-boundary-16233/boundary.json`，原始响应 SHA-256 `c244e2ba0dea20e8133ebbceee37a76be7a3e9bc2a47740979401e14b1934707`。

## 边界

- 第三方公开视图，不是 X 第一方 API 证明；关键信息仍需和原始页面或官方记录交叉核对。
- 所有结果 `complete=false`；一页 20 条只是样本。直接回复不包含回复的回复，线程受 `max_tweets` 限制。
- 受保护帖、登录后关注流、已删除内容不在匿名范围内。
- 媒体地址交给单独的必读媒体流程；本适配器只记录地址，不代替视频/图片查看。