# TikTok 匿名回复游标（1.6.157）

`scripts/research_tiktok_direct_replies.py --roots <根评回执> --output-dir <目录> [--proxy ...]` 读取公开 `www.tiktok.com/api/comment/list/reply/`，按根评论的 `reply_total>0` 展开回复。该接口的 `has_more=0` 会在还有下一页时出现，所以适配器只以空批次、游标停滞或无新增节点作为停止条件；`has_more` 只作为回执字段保存。

线上输入为 1.6.155 的 2419 条根评回执，其中 111 个根带回复提示。固定匿名代理下读取 226 个公开回复页，获得 **188 条唯一真实回复**，提示总数 200，零失败请求。原始页与 SHA-256 留在 `assets/live-receipts-1.6.157/tiktok-direct-replies-full/`，结果 SHA-256 `10f6df5438bdabff3fee9f345585a8a2888565adb17e24e3519075fe32f44d85`。

这不是完整树：平台提示只作线索，回复内的 `reply_to_reply_id` 是目标线索而不是已读节点证明；结果始终 `complete=false`。不登录、不读用户 Cookie/令牌/profile、不绕验证码、不轮换身份或出口。

## 用法

```text
python scripts/research_tiktok_direct_replies.py \
  --roots assets/live-receipts-1.6.155/tiktok-direct-window/tiktok-direct-window-result.json \
  --proxy http://host:port \
  --output-dir <目录>
```
