# B站全层弹幕特殊层完整保留与图像实读（1.6.308）

本轮继续 B站，未转向其他平台。公开文档把 BAS 弹幕列为 `DmWebViewReply` 的 `specialDms` 专包，把互动弹幕列为同一元数据中的 `commandDms`；普通 `seg.so` 分段不会包含这些层。此前适配器已经能自动发现专包，但统一回执只保存原始 BAS 二进制和前 20 条摘要，完整解码结果没有进入可检索回执；同时 `--max-nodes 5000` 默认值曾造成截断误报。

1.6.308 把默认预算提高为 50000，并把 BAS 解码后的全部 164 条 entry（含原始 `text_7` 脚本）写入 `bas-package-1.decoded.json`；互动命令和表达式不再受 `max_nodes` 截断；XML、并集分别增加 `rows_available`、`truncated_by_max_nodes` 和 `danmaku-union-full.txt`。站点发布的表达式图片也随回执下载并计算 SHA-256。

## 实测

- `BV1xx411c7mD` / cid `62131`：回执 `assets/live-receipts-1.6.308/bilibili-all-layers-final-bv1xx411c7md/bilibili-danmaku-union-result.json`，SHA-256 `a73179eeeb964883d7145bd8e4e1df883a59680a4f2212c5ad0c7e33b1205686`。提示 6000；XML 3600、分段 1828、BAS 唯一文本 155、表达式 7、并集 2279。BAS 原包 155263 字节，SHA-256 `7eb664d1c2480a02f6d7503c7bacc7c91c7a20a2322f400ffc282ed121d6dc33`；完整解码文件 206287 字节，SHA-256 `2ced822ea361017d321299107f742ad421737da2838584656f5432ff57092e90`，164 entry、163 条 mode=9 命令。已保留的 BAS 文本包括“察觉到的时候　时光已经过去”“你好bilibili!”“嗚呼　華のように鮮やかに　さあ”“朧深に隠れた　焦燥”等中日文歌词和欢迎弹幕。
- `BV12VNceDE4R` / cid `28221639909`：回执 `assets/live-receipts-1.6.308/bilibili-all-layers-final-bv12vnceDE4R/bilibili-danmaku-union-result.json`，SHA-256 `3ef76688eb9a562e4e044d97c3a544d1fa1d524779f5634cc41c5defec696e64`。提示 10971；XML 9600、分段 5098、互动命令 2、表达式 7、并集 7585。互动命令为 `#VOTE#`「程心是职业选手吗」和 `#GRADE#`「维德准头打分」，后者均值 8.4、评价数 1719。该轮 `special_danmaku_url_count=0`，不虚构 BAS 包。
- 两个目标的 `xml.truncated_by_max_nodes` 与 `union.truncated_by_max_nodes` 都是 false，完整并集文件分别是 `danmaku-union-full.txt` SHA-256 `5aacce7d369baf8b9e24ca392072b38de2eccebd2b405f8d2a42ffe538225fb7` 和 `d5fa432f9246f6459dd8ab91c3b1dd423f6fa5484e2e92c3b2f883233626a17e`。
- 表达式图片已下载。两张图片 SHA-256 均为 `b8353fcb9fddf3362ba49739d02b18959f5b812451836373a372cbde6ea2fa0a` 与 `7e5712c97bf9527d872439cba181892959d2baf9da0cfacd763104ea8a403b3f`，模型直接查看后确认：第一张是红底黑边的“前方高能”警示字幅，第二张是荧光紫绿粉描边的“OHH”图形。后者的第二个图片字节只出现在较早的手动实读目录 `bilibili-all-layers-decoded-bv12vnceDE4R/expression-2.png`，最终统一回执只保留元数据给出的同一张“前方高能”图，未把不同 URL 的图片混淆。

## 边界

提示数 6000、10971 只是站点口径，不能当完整覆盖；分段读数在本轮与 1.6.293 之间有波动，所有结果仍是匿名公开窗口，`complete=false`。BAS 脚本按原文保存，不重放渲染效果；互动命令只记录站点 payload，不投票或打分。没有登录、读取 Cookie 值、令牌、浏览器 profile、绕验证码、轮换身份或付费调用。
