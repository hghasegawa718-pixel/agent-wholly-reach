# 1.6.343 马蜂窝 POI 公开评论窗口闭合

此前 1.6.334 只看到 `pagelet.mafengwo.cn` 的固定 5 页 / 75 条窗口，并把 POI `3474` 标为匿名边界。`www.mafengwo.cn` 在本轮由腾讯验证码 WAF 接管，浏览器和普通 HTTP 都落到验证壳，不能绕过。继续从公开代码线索找到另一条匿名端点：

`https://wxapp.mafengwo.cn/gonglve/poi/?jsondata={"data_style":"comment_list","filter_style":"comment","filter":{"poiid":"3474","tag":0},"page":{"no":1,"num":30}}`

它返回结构化 JSON，`data.page.next` 明确给出是否还有下一页。`tag=0..10` 是互相独立的公开窗口；`tag=-1` 和 `tag>=11` 返回空列表。逐窗翻到 `next=false` 的结果：

| tag | 页 | 唯一评论 |
| --- | --- | --- |
| 0 | 20 | 600 |
| 1 | 15 | 369 |
| 2 | 12 | 276 |
| 3 | 17 | 403 |
| 4 | 8 | 202 |
| 5 | 8 | 164 |
| 6 | 6 | 108 |
| 7 | 6 | 140 |
| 8 | 5 | 106 |
| 9 | 5 | 109 |
| 10 | 5 | 117 |

11 个窗口合计 **2230 条唯一主评**，每个窗口都以 `next=false` 正常终止。旧的 pagelet `type=0/1` 五页窗口提供 150 条主评，其中 66 条不在 wxapp 并集中；另有 98 条内嵌回复。两边主评并集 2296 条，加内嵌回复共 2394 个可读文本节点。pagelet 分页器仍提示 11978 条，这个提示是服务计数，不能当覆盖数；本项的 `complete=true` 只覆盖上述终态公开窗口和并入的 pagelet 节点，不声称读到 11978 条或完整回复树。

评论配图共 4439 个 URL，实际下载 4339 张（99 个 HTTPError、1 个无效 URL），生成 25 张联系表并逐张查看。可见内容集中于故宫博物院建筑与殿宇、馆藏青铜器/玉器/瓷器/金器、游客照、指示牌与地图、餐饮、雪景、花木和夜间灯会。原始图片与联系表在工作区，SHA-256 见回执。

全程不登录，不读取 Cookie、令牌或浏览器 profile，不绕验证码，不轮换身份，不付费调用。`data_style` 与 `filter_style` 的其它候选值返回业务错误码，未作为有效窗口采用。

复现：

```text
python scripts/research_mafengwo_wxapp_closure_1775.py --poi-id 3474 --proxy <PROXY> --output-dir <OUTPUT>
python scripts/research_mafengwo_poi_comments.py --poi-id 3474 --types 0,1 --proxy <PROXY> --output-dir <OUTPUT2>
```

回执：[manifest.json](assets/live-receipts-1.6.343/mafengwo-wxapp-closure-1775/manifest.json)。
