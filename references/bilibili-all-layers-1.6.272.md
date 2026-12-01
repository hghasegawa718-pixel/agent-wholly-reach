# 1.6.272 B站弹幕多层并集

此前 XML、分段 protobuf、BAS 包和互动命令分别有适配器，但读取一个视频时需要手工串联，而且 BAS 包地址要先从元数据里找。本版新增 `scripts/research_bilibili_all_layers.py`：一次输入 BV/av/URL，按公开 view 元数据解析 cid，随后读取 XML 窗口、浏览器分段 protobuf、`DmWebViewReply` 中的 BAS 包地址和互动命令，并把各层文本合并成带来源标注的去重并集。所有原始包和响应分别留存 SHA-256。

## 线上结果

- `BV1xx411c7mD` / cid `62131`：回执 `assets/live-receipts-1.6.272/bilibili-all-layers-bv1xx411c7md/bilibili-danmaku-union-result.json`，SHA-256 `6ba11775836bc04a025ff1a95ce0244e015717bee6bff8219b7e14ca776b5a1a`。提示 6000；XML 857、分段 993、BAS 155、表情 7 个唯一文本，并集合计 1949。自动发现并解析 1 个 BAS 包（164 条、163 条命令）。
- `BV1Qy4y1y7nn` / cid `236871317`：回执 `assets/live-receipts-1.6.272/bilibili-all-layers-bv1qy4y1y7nn/bilibili-danmaku-union-result.json`，SHA-256 `5366771ee56b50d76d7f7e3370f301229bd3c844b9d95cd188a4302d2f7722b6`。读到 `#UP#` 命令「这个视频没有恰饭！别紧张！」。
- `BV12VNceDE4R` / cid `28221639909`：回执 `assets/live-receipts-1.6.272/bilibili-all-layers-bv12vnceDE4R/bilibili-danmaku-union-result.json`，SHA-256 `4d991072cb9c9a93b950e17746fa43803261fd14b233ce05f864435c43c4ed3f`。提示 10971；XML 4592、分段 4642、互动 2、表情 7 个唯一文本，并集 5683；互动命令为 `#VOTE#` 与 `#GRADE#`。

## 边界

并集只是各匿名来源的可见窗口之和，仍标 `complete=false`；提示数不代表已读条数。BAS 脚本保留原文与 `bas_content`，不重建渲染效果；互动命令只读站点给出的标题和 payload，不投票或提交。只输入数字 cid 时公开 view 接口不能反查 bvid，但浏览器分段层仍能读到有界样本；回执 `bilibili-all-layers-62131`（SHA-256 `da607ea6d1cabc94c15d96c854955d4095efd9bdc040c40ec2ffb5523c8b2e0f`）记录了这一输入形式。全程不登录、不读 Cookie/令牌/profile、不绕验证、不轮换身份。
