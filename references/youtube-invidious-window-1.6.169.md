# YouTube Invidious 第二实例扩窗（1.6.169）

1.6.168 的 `inv.nadeko.net` 在深跑第 38 页遇到 429。本轮按公开实例候选清单重新探测 34 个匿名入口，回执 SHA-256 `35a0c198aecb9cfbbe6f48527db8a77399854f1b900c56b35351737d76010f03`；多数候选为 SSL/5xx/挑战，`inv.zzls.xyz` 的 `GET /api/v1/comments/dQw4w9WgXcQ` 返回 JSON，含 20 条评论、根 `continuation` 和 `has_continuation=true`。

固定匿名代理下两次有界读取：

- 主跑（`--instance inv.zzls.xyz --root-pages 50 --max-roots 1000 --max-reply-pages 80`）：51 个根页、1000 个唯一根、326 个带回复提示的根、31 个回复页、237 条父子边、1237 个唯一节点。回执 SHA-256 `432f08a9a74c37bbf4d682b8c31bf7a342f67509ce64ad9ee23da6ad943f7869`。
- 提高根预算到 5000、回复页 80 的第二次跑：31 个根页、600 个根、2 个回复页后 `rate_limited`，610 个节点。回执 SHA-256 `e03696c15cbce663bb57ac52dceb9e832a181982d217acb4559a481d6ad6ca2d`。这次没有新增节点，保留为限流边界，不把重试当成新覆盖。

`research_youtube_invidious_union.py` 按评论 ID 合并 901 节点基线、1.6.168 两份回执和本轮两份回执：**1608** 个唯一节点，较基线新增 707，较 1.6.168 的 1325 节点新增 **283**；并集回执 SHA-256 `c54051ca328cc0a9e578e19790fcc416eeefdba119db05a3995dbce8924d9799`。平台提示总数只作覆盖线索；结果仍是 `complete=false`。

可复用命令：

```
python scripts/research_youtube_invidious_tree.py --video-id dQw4w9WgXcQ --instance inv.zzls.xyz --root-pages 50 --max-roots 1000 --max-reply-pages 80 --output-dir <目录> --proxy http://127.0.0.1:7890
python scripts/research_youtube_invidious_union.py --sources <基线> <1.6.168 浅跑> <1.6.168 深跑> <本轮主跑> <本轮限流跑> --output-dir <目录>
```

不登录、不读用户 Cookie/令牌/profile、不绕验证码、不轮换身份或出口；第三方 Invidious 实例随时可能消失或改变，所有样本都是有界匿名窗口。
