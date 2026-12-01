# 1.6.342 飞猪公开商品详情与评价完整闭合

本轮只盯飞猪商品 `19913996656`。旧记录显示匿名可读 20 条评论，重复访问会触发验证码；Jina 正文没有评论节点。新的页面网络观察发现页面自身使用公开端点：

`https://traveldetail.fliggy.com/async/queryRateList.do?id=<ITEM_ID>&tagId=:0&pageNo=<N>&sort=0&pageSize=20`

无浏览器上下文的直接 HTTP 请求会落到会员异常 HTML，这不是登录凭据问题，而是页面上下文差异。实际闭合路线是：新开匿名 Edge 页面加载商品页，然后在同一页面内用普通同源 `fetch` 依次读取分页。全程不读取 Cookie、令牌、浏览器 profile，不处理验证码，不轮换身份，也不付费调用。

10 页全部 HTTP 200，每页 20 条，最后一页 17 条；接口提示总数 197，`rateId` 去重后正好 197，`complete=true`。其中 56 条带商家回复，59 条带追评，6 条评价含 11 张图片。

媒体也按规则实际获取并读取：11 张 AliCDN 评论图片下载后生成 contact sheet 并逐图查看；商品视频 8,826,667 字节，SHA-256 以回执为准，ffprobe 显示 H.264 1280×720、AAC 44.1kHz 双声道、31.138 秒，无内嵌字幕流。抽取 1/5/10/15 秒四帧和 10 秒音轨波形后实际查看：图片与视频帧包含华清宫、兵马俑展陈、世界遗产标识、景区门楼、旅游大巴、导游与游客等可见信息；波形显示连续音轨。

脱敏回执见 [manifest.json](assets/live-receipts-1.6.342/fliggy-review-closure-1774/manifest.json)。原始分页响应和媒体文件只保留在工作区并按 SHA-256 引用；回执不包含 Cookie、签名值、令牌值或浏览器 profile。

复现命令：

```text
node scripts/capture_fliggy_reviews_1774.mjs <ITEM_ID> <OUTPUT_DIR>
python scripts/research_fliggy_review_closure_1774.py --receipts assets/live-receipts-1.6.342/fliggy-review-closure-1774
```
