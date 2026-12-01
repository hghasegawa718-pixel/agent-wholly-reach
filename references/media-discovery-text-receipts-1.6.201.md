# 媒体发现扩展到文本回执（1.6.201）

1.6.198 的媒体发现只扫描 JSON 回执。1.6.201 把扫描范围扩展到 `.json`、`.xml`、`.html`、`.htm`、`.txt`、`.md`，因此社媒页面 DOM 导出、RSS/XML 原文和 Markdown 记录中的视频页、图片、音频与文件 URL 也会被去重并实际读取。签名查询参数仍被跳过且不保存值，扫描文件数与大小仍有上限。

HTML 夹具实测：一个公共 PNG 与一个带 token 的签名 URL，识别出 1 个候选、跳过 1 个签名，PNG 成功下载并读取。回执 SHA-256 `471b620861f636d76e5dbf1ed990bd64d1eb52046463169dbff37e61d44f7429`，适配器脚本 SHA-256 `fa59b97806fb398ed96a23d9b2b4b4818d883bc6911c6bc0931c26bf34069ae7`。结果仍为 `semantic_review_required=true`、`complete=false`。