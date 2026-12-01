# 高德 POI / 评论摘要授权补全契约（1.6.123）

2026-11-20 匿名读取 Apify 官方 Actor 元数据，确认公开 Actor `zen-studio/amap-places-scraper`（ID `3rGXyh4kWAdtrE9vG`）存在，官方 `inputSchema` 可从 build `8PcBavjG1oZUxatUG` 读取。原始回执在 `assets/apify-amap-contract-1.6.123/`：metadata SHA-256 `542f85293e9c8b912427264497fd5baaa7ff0b6b236edb9557d57d7231de9f2a`，元数据 7398 字节，输入契约 9098 字节。

这是一条**用户自有 Key 的授权补全路线**，不是匿名路线。`research_apify_actor.py` 默认只规划、不联网；只有显式 `--send` 才使用用户环境变量中的 Apify token。插件不打包、不打印、不写回 token，不自动重试，也不代替用户付费。

```text
python scripts/research_apify_actor.py --actor zen-studio/amap-places-scraper --payload-json '{"query":["火锅"],"city":"成都","maxResults":20}' --output-dir <新目录>
```

官方输入键：`query`、`category`、`city`、`coordinates`、`maxResults`、`includeDetails`、`placeUrls`、`minRating`、`minReviewCount`、`priceMin`、`priceMax`、`searchMatching`、`feedback`。支持关键词+城市、坐标周边或直接给 POI 链接/ID。计费为 `PAY_PER_EVENT`：`place-scraped` 0.00399 USD/条、`place-details` 0.00199 USD/条，实际以官方页面和账户为准。

输出范围包括 POI 身份、地址、坐标、评分、评论摘要、营业时间、图片和热度字段。**评论摘要不等于完整评论树或回复树**，结果保持 `complete=false`。匿名高德原始 POI 评论仍不可得；这条路线只给研究者在授权后补齐消费评价信号的可验证选项。
