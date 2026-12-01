# Nitter HTML 时间线分页（1.6.244）

固定出口 `http://127.0.0.1:7890`，不登录、不读取 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份；所有读数 `complete=false`。

上一版的 RSS 时间线每账号只有约 20 条。改用公开 HTML 时间线并跟随站点自己的 “Load more” 游标后，`nitter.mie.foundation` 上 Reuters 15 页读到 300 条唯一状态，其中 280 条不在此前 1795 条并集里；另外 8 个账号各 10 页读到 173–200 条。13 份 HTML 回执合计为并集新增 1623 条唯一状态，达到 3418 条。

边界同样保留：`nitter.mizuki.st` 的 HTML 时间线触发 BOT_CHECK，`nitter.kareem.one` 也是 BOT_CHECK，`shitter.thepixora.com` 返回 NO_PUBLIC_ITEMS。这些都不是成功样本。所有分页都有 stop_reason，未把 PAGE_LIMIT 当成账号全量。

新增离线适配器 `scripts/research_nitter_timeline_union_1644.py`，接受搜索并集或上一版时间线并集作为基底，只读已保存回执、按 id 去重并保留来源；不发网络请求。

## 回执

- `assets/live-receipts-1.6.244/nitter-html-union-1644/nitter-timeline-union.json` SHA-256 `2d5cb43744323de6250218d32cc67974ff24a2c83ec2b08674f84a5a555db22f`
- `assets/live-receipts-1.6.244/nitter-timeline-html-reuters-deep/result.json` SHA-256 `f89e77880bf794b39336072729e6f9ec71b8a5193eee28022d591d1c715ae279`
- `assets/live-receipts-1.6.244/nitter-timeline-html-AP/result.json` SHA-256 `6aac891062d61c2cdb2e0e8f81f3114116cad177745299ae17735a0cdf9abd2b`
- `assets/live-receipts-1.6.244/nitter-timeline-html-NASA/result.json` SHA-256 `e2e92e9bff8882ac93d7d7fe5eb281db79673f0aca116340d91448b414d2ca65`
- `assets/live-receipts-1.6.244/nitter-timeline-html-nittermiefoundation/result.json` SHA-256 `f8bf4405edabead47bc83e8558dfb933c63eb9dba9cc2b3dac142998e45e734f`
- `assets/live-receipts-1.6.244/nitter-timeline-html-reuters/result.json` SHA-256 `f1608620da742247e1ed49a562efbd589cc041de5dd7c4e03e5da880b4f3118d`
- `assets/live-receipts-1.6.244/nitter-timeline-html-shitterthepixoracom/result.json` SHA-256 `a6c7c148426621cb87220bf73b8626faf69d5a39a59fcd598f6f8b4347d72fb4`
- `assets/live-receipts-1.6.244/nitter-timeline-html-nitterkareemone/result.json` SHA-256 `4c4a9992fd13a1c37779563e02517e107a42534304c4575e6a8ad3ff2141ec60`
- `scripts/research_nitter_timeline_union_1644.py` SHA-256 `e0dce7ec44f7340cd0dc8193f7fa55156ebe0801be760c504b74891ce4678a63`
