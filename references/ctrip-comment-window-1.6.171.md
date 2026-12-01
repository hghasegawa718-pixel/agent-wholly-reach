# 携程公开点评匿名扩窗（1.6.171）

本轮在固定匿名代理 `http://127.0.0.1:7890` 下直接验证 `POST https://m.ctrip.com/restapi/soa2/13444/json/getCommentCollapseList`。请求头的 `auth`、`ctok`、`cid`、`xsid` 均为空；不登录、不读取 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份或出口。首次接口回执 SHA-256 `6a0cd586ad6fd91adb17a21254835ada596992c4e482150eaa20be25c7d0bf06`：HTTP 200，返回 10 条真实点评，`totalCount=6018`；只给 `poiId` 的变体返回空，使用 `resourceId` 才能稳定读到正文。

分页和配置窗口接口级验证：

- 稀疏翻页回执 SHA-256 `079ef6d13b6650e3beabeb8ba0332b4b321364a094c1559b044cbf63802a3615`：采样页合并 350 条唯一点评，80 页后为空。
- 五种 `sortType:collapseType` 配置（`6:1`、`1:1`、`3:1`、`6:0`、`1:0`）各跑 61 页、每页 50 条；配置探测回执 SHA-256 `0f5f447e3ae67b1c94c3a64de968f8d9d371fee992e228640b465ee6b9cfc16e`。单独端点另测到 `resource-only` 变体 200/10 条、`totalCount=6831`。
- 独立回复端点 `getCommentListByResourceId` 返回 403/404；`getCommentCollapseList` 的 POI+resource 回复变体返回空。回执 SHA-256 `d5d79371afadee1191a09d9c3a6532a0e24aa1fbaf14b40bcd77eee4bb4d73d4`。可展开的 `replyInfo` 只在部分主评里内嵌，不能当完整回复树。
- 其他公开目标也返回真实正文：资源 `3244` 提示 33080 条、资源 `229` 提示 85070 条、POI `10559342` 提示 8084 条。回执 SHA-256 `987ff24522e22ed93e400d140e41944520f3141c7eb03131f3f39f8730cd5d6d`。

可复用命令：

```
python scripts/research_ctrip_comments.py --resource-id 126481 --configs 6:1,1:1,3:1,6:0,1:0 --pages 61 --page-size 50 --pace 0.02 --proxy http://127.0.0.1:7890 --output-dir <目录>
```

深跑回执 SHA-256 `420c02b016f097fd2d4aeed0a5d8452a44677c89a9f2b8f296e73437e8a8c17f`：实际抓取 305 页，五个窗口分别新增 3050、965、0、333、146 条，去重后 **4494** 条唯一点评；`hinted_total=6831`，其中只有 20 条主评带内嵌 `replyInfo`。所有结果 `complete=false`：平台提示总数只是覆盖线索，独立回复树仍未解决，公开 SOA2 端点也可能随时改变。结果只保留 `commentId`、正文、评分、时间、有用数、回复数、IP 属地和内嵌回复文本；空 `auth` 头、代理状态和禁止绕验证码标志写入结果，凭据值不落盘。
