# 1.6.174 快手子回复窗口与公众号评论边界

## 快手 `visionSubCommentList` 匿名可达

用非持久浏览器打开公开短片 `3x939pzdn2kawvw`，正常点击页面自身的 10 个展开控件后，站点自行发出 10 次 `visionSubCommentList` 请求。其中一次完整回执包含 9 条 `subCommentsV2` 子回复，每条都有 `commentId`、`authorName`、`content`、`replyToUserName` 和 `timestamp`，游标状态为 `pcursorV2=no_more`。这是对既有“子回复端点超时/验证码”判断的更新：匿名 RPC 本身可达，但窗口在 `no_more` 后耗尽，仍是 `complete=false`。

`research_kuaishou_sub_gate.py` 现在把站点回执里的 `subComments` 与 `subCommentsV2` 投影成可复用的子回复列表，附带父评论 ID、来源字段和游标状态；同一 `commentId` 去重。原始 GraphQL 请求/响应和 SHA-256 保留，不重放签名、不读 Cookie/令牌/profile、不绕验证码。另一次复核只得到 0 条子回复，说明该窗口有波动；原始 0 条结果同样保留，未把波动写成稳定覆盖。

原始证据：`assets/live-receipts-1.6.174/kuaishou-sub-window-1186/`。其中 `sub-comment-projection.json` 由同目录已保存的原始回执派生，并记录来源回执 SHA-256。

## 微信公众号评论边界

公开文章 HTML 中能提取 `comment_id=3307674723606134785`、`__biz=MzAwMzgwMzI2NQ==`、`appmsgid=2649531386`。把这些公开参数代入 `mp.weixin.qq.com/mp/appmsg_comment?action=getcomment` 后，无论是否附带文章 Referer、移动端 UA 或 `scene=0`，都返回同一份 2138 字节“验证”页（SHA-256 `068d9ab18cbfcf8b5ad8370acd5d98eb6fd79f050f01896f1bf1524a160c5134`）。新增的 `wechat_mp_comments` 边界目标把这一结果固定为可复现回执；公众号正文适配器仍只声明正文，不声明评论。
