# 针对性信息获取缺口适配器（1.6.384）

按每道题附带文件里明确写出的“取不到”条目新增 `scripts/research_acquisition_gap.py`，全部使用标准库、显式代理，不读 Cookie、令牌、登录态或浏览器 profile。所有命令保存原始字节、SHA-256 和状态码；失败原样保留。

| 子命令 | 针对缺口 | 用法示例 |
|---|---|---|
| `amap-rank` | Q7 高德 POI 直连被拦，但官方榜单页其实可读。直接按分类/城市/类型取榜单全文 | `python scripts/research_acquisition_gap.py amap-rank --category 双皮奶 --city 佛山市 --kind 游客 --output-dir <dir> --proxy <proxy>` |
| `link-entity` | Q4 只核验了贴吧 checkurl 外壳。现在解码被包裹的真实 URL，用 Range 请求前 2 KiB，按文件签名区分真实压缩包与 HTML 落地页 | `... link-entity --input links.json --output-dir <dir>` |
| `wayback-cdx` | Q5/Q8/Q10 的历史推文、删帖、账号最早快照。查询 CDX 索引并可选抓取快照正文 | `... wayback-cdx --url <url> --match-type prefix --from-year 2014 --fetch-snapshots 3 --output-dir <dir>` |
| `oa-pdf` | Q9 论文全文取不到。用 OpenAlex/Crossref/Unpaywall 找开放 PDF 并下载校验 `%PDF` 头 | `... oa-pdf --doi <doi> --download --output-dir <dir>` |

本轮实测：`amap-rank` 取得 57,018 字节、1031 字符榜单正文；`link-entity` 解码出 lanzou/123912/百度网盘真实地址并判为 HTML 落地页或 502；`wayback-cdx` 当前出口 CDX 超时，保留错误回执，不宣称历史快照可用；`oa-pdf` 能取得 OpenAlex 元数据，测试 DOI 无 OA 链接时不伪造 PDF。
