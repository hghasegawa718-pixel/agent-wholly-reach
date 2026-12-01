# B站弹幕全层语料与截断修复（1.6.293）

本轮继续 B站，未转向知乎或其他平台。此前 1.6.293 候选里的 `bilibili-layer-union` 回执把 XML 唯一文本写成 7462，但同一批原始 `danmaku-union.txt` 只有 5000 行；根因是 `research_bilibili_all_layers.py` 默认 `--max-nodes 5000` 截断了 XML，而实际 XML 有 9600 行。这个错误回执已经删除，不随 1.6.293 发布。

新的实测以 `BV12VNceDE4R`（cid `28221639909`）为目标，使用 `--max-nodes 20000` 重跑匿名全层读取：

- XML：`https://comment.bilibili.com/<cid>.xml`，9600 行，唯一 dmid 另计。
- 浏览器分段：25 段、5339 条文本。
- WBI/APP 分段：1.6.292 回执保留的 23 段、5337 条 protobuf 消息，其中 WBI `-352` 时显式切到 APP，不做自动重试。
- 互动命令 2 条：投票“程心是职业选手吗”和打分“维德准头打分”，payload 原样保存。
- BAS 包 0 个，表情变体 7 条。

`research_bilibili_danmaku_corpus.py` 在没有网络、没有登录材料的前提下，从已保存回执重建语料：原始观测 20285 条，按规范化文本去重后 7640 条，按 XML dmid 与 protobuf 字节身份去重后 14937 个身份。原始回执：

- `assets/live-receipts-1.6.293/bilibili-all-layers-full-bv12vnceDE4R/bilibili-danmaku-union-result.json` SHA-256 `ffa1824e98beb8e36e52734dc0866549df42aab4e6c30094b8d416e401a43e29`
- `assets/live-receipts-1.6.293/bilibili-danmaku-corpus-bv12vnceDE4R/danmaku-corpus-result.json` SHA-256 `3412c2d4817e90b66515c2919ee696b46330aa8b026a686401dba8418a81f27c`

`view`/`meta` 给出的 12324、10971 只是提示数，且不同来源口径不同；身份并集 14937 已超过提示数，说明提示数不能当覆盖证明。语料仍然是匿名公开窗口的并集，`complete=false`，不声称完整弹幕树。没有读取 Cookie、令牌、浏览器 profile，没有绕验证码、轮换身份或调用付费服务。
