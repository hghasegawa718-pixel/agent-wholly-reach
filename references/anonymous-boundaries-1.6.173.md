# 1.6.173 匿名边界复核与飞猪正文回退

本轮用固定出口 `http://127.0.0.1:7890` 对仍然影响研究的若干障碍做了一次接口级复核，并把可复现回执放进包内。所有结果都不登录、不读 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份，所有样本 `complete=false`。

## 新增边界目标

`research_anonymous_boundary.py` 增加五个目标：

| 目标 | 实测结果 | 判定 |
| --- | --- | --- |
| `zhihu_comment_api_v4` | HTTP 403，响应 0 字节 | 公开问题评论 API 匿名不可用；Tardis 正文路线不受影响 |
| `jd_pc_comment_api_v2` | HTTP 403，响应 0 字节；页面另见 PC 频控页 | 京东商品评价匿名不可用，不能把频控当成功 |
| `dianping_mobile_review` | HTTP 200 但响应体是 `verify.meituan.com` 验证壳 | 大众点评原始点评不可匿名取得 |
| `fliggy_item_page` | HTTP 200，页面公开详情；再次请求出现滑块验证 | 浏览器路线不稳定，正文可用但评论不在 DOM |
| `mafengwo_poi_page6` | 第 6 页响应与第 5 页逐字节相同（SHA-256 `ad7e6ad1816dac8f04c1353f756bd20bc77ffc93a1142ffa26b22f903196146b`） | `rank=latest`、`with_reply=true` 不能扩窗；pagelet 把超出页钳到第 5 页，提示仍是 11978 条 |

马蜂窝额外探测：`rank=latest` 与 `with_reply=true` 的 1–8 页响应哈希和未加参数的基线逐页相同，说明这两个公开字段不改变匿名窗口。

## 飞猪正文回退

`research_fliggy_jina_detail.py` 通过公共 Jina Reader 读取公开商品详情页，保存原始 markdown 与 SHA-256，只投影标题、章节标题和短摘录。实测商品 `19913996656` 返回 17066 字节，SHA-256 `6a0c8386a1d05c62ab646112924c6f42f6d704d8990b4df5bbe890eb6b49adc3`；正文可读，但 reader 输出没有评论节点，`reviews=[]`，`review_projection=reader_output_has_no_comment_nodes`。这是支付宝/滑块拦截时的正文回退，不是点评覆盖。

## 证据与边界

原始回执在 `assets/live-receipts-1.6.173/anonymous-boundaries-1185/`。请求体中的 `requestCode`、`token` 一类值按既有脱敏规则处理；没有保存登录态或请求头。

这些边界只说明当前固定出口下的匿名可达性，不证明登录用户看不到内容，也不证明付费数据服务无效。提示计数仍是服务方计数，不等于已读条数。
