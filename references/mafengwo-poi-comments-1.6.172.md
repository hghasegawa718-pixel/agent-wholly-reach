# 马蜂窝 POI 点评匿名扩窗（1.6.172）

固定匿名代理下直接请求公开页面片段接口 `GET https://pagelet.mafengwo.cn/poi/pagelet/poiCommentListApi`，参数为 `{"poi_id":"3474","page":N,"just_comment":1,"type":0}` 的 URL 编码 JSON。请求只有普通浏览器 User-Agent 和来源页，不带登录、Cookie、令牌或浏览器 profile。接口探测回执 SHA-256 `10dd60192dad6451680b4917e96402dc4f4451e9e8a653fb51fcff8b7109f044`：页面片段域名 HTTP 200 并含 `html` 与 `controller_data`，其他两个域名分别返回 404 或 202 外壳。

接口回传的 HTML 每页 15 条点评。故宫 POI `3474` 的 `controller_data.comment_count=11978`，分页控件只给出 **5 页**；`page_size`、`pagesize`、`limit` 参数都不能改变每页条数。适配器从点评正文里的 `data-comment_id` 取稳定 ID，并保留作者、评分、时间、正文、图片数和内嵌回复。

有界实测：

- 浅跑 2 页：30 条唯一点评、89 条内嵌回复，SHA-256 `e16dfe2ddccedc3b675cfa6910972c4b1c4928ddd6e42f00b184455d996bcd06`。
- 深跑 10 页预算：前 5 页各新增 15 条，第 6、7 页重复后停止；75 条唯一点评、94 条内嵌回复，`hinted_total=11978`、`hinted_pages=5`，SHA-256 `db55eeec66c34ac5b00ed94d9c2e4cf7a901d3a729a6c9b9f2784edf3bec6da2`。
- `type=1` 单次请求遇到 URLError，`type=2` 为 200 空窗口；没有自动重试，也没有把空窗口写成成功覆盖。

可复用命令：

```
python scripts/research_mafengwo_poi_comments.py --poi-id 3474 --pages 10 --pace 0.02 --proxy http://127.0.0.1:7890 --output-dir <目录>
```

匿名窗口只暴露 5 页 / 75 条主评，平台提示仍是 11978；所有结果 `complete=false`。原始 HTML 不落盘，只保留每页 SHA-256 和筛选后的公开字段；公开页面片段接口随时可能改变。不登录、不读 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份或出口。
