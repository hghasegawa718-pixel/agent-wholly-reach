# Nitter 搜索 RSS 多回执确定性并集（1.6.186）

`research_nitter_rss_union.py` 只读取已保存的 `research-nitter-search-rss-v1` 结果，按状态 ID 去重并保留来源顺序、查询、作者、正文片段和每个回执的 SHA-256；它不联网、不读 Cookie/令牌/profile，也不会把有界样本写成全量。

用 1.6.180 的 58 条回执与 1.6.185 的 40 条回执回算，增量依次为 58 与 20，确定性并集为 **78 条唯一状态**，与此前人工核对一致。并集回执在 `assets/live-receipts-1.6.186/nitter-rss-union/nitter-rss-union.json`，`complete=false`。

用法：`python scripts/research_nitter_rss_union.py --receipts <回执1.json> <回执2.json> --output-dir <目录> --label <名称>`。同一目录已存在并集文件时拒绝覆盖，避免无声改写证据。