# Instagram 免登录评论窗口扩展（1.6.163）

把公开仓库 `toolzerhub/instagram-scraper` 的免登录评论抓取器随包封装（MIT，源码、README、LICENSE 与依赖清单都在 `assets/instagram-toolzer-1.6.163/`）。它用 curl_cffi 请求 Instagram 自己的 logged-out GraphQL 操作 `PolarisLoggedOutDesktopWWWPostCommentsPaginationQuery`（doc_id `27261273046856309`），只用正常公开 Referer，不登录、不读用户 Cookie 或令牌、不绕验证码、不换出口。

固定匿名代理下实测目标帖 `DfajF1zvsbl`，`--limit 5000` 实际读到 **2457** 条唯一根评论后游标耗尽。与已封装的 2518 节点 Instagram 并集按评论 ID 去重后，新增 **118** 个节点，并集达到 **2636**，提示总数 14725。原始评论回执 SHA-256 `23fbadd86a82bce0db991deb5427f1b35c678f6ac3ac55f544a3c5b27fb0a3a9`；合并回执 SHA-256 `87394a0b012f05ec90f5a75da2b2c63b6b9c31f716588d4d880f7e3a8a527ceb`。

复用现有并集：

```text
python scripts/research_instagram_toolzer_union.py \
  --comments <toolzer comments.json> --prior-union <既有并集回执> --output-dir <新目录>
```

新抓取则传 `--shortcode <短码> --limit <数量> --proxy <匿名代理> --scraper assets/instagram-toolzer-1.6.163/instagram_scraper.py`。脚本在发送前校验参数，目录必须为空；只保存评论正文和回执哈希，不保存凭据。

这是窗口扩展而不是全量树：两条来源都只有有界根评论，子回复不在该路线内；结果 `complete=false`，提示总数 14725 只作覆盖线索。
