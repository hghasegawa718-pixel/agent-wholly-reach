# Redlib 实例复活与游标边界（1.6.166）

1.6.111 记录过 15 个 Redlib 实例全部限流、拒绝或挑战，`usable=[]`。本轮按官方实例清单重新探测 11 个 HTTPS 实例，`redlib.zanity.net` 的首页和目标帖页均返回 HTTP 200；其余实例仍为 429/403/418 或返回不含目标的页面。实例扫描回执 SHA-256 `593a142dc7dbf044e2af605c77ad0606be2f929473830b10bb4994d493741cf6`。这条记录更正了此前「全部不可用」的状态，但**没有**扩大匿名覆盖。

在固定匿名代理下读取 Reddit 帖 `1xtzyoo`：

- 六种排序（confidence/top/new/controversial/old/qa）共 952 个唯一评论节点，与 1.6.161 的 9072 节点并集按 ID 全部重合，新增 0。回执 SHA-256 `f6cde19a3bc21706c4da1e99bab292b456ad3eeb92c3876ebbbe6430b3f385c8`。
- 跟随页面里的公开 `?cursor=` 和「More comments」链接做有界跟踪，6 页读到 1103 个唯一节点，仍全部落在既有并集内，新增 0。回执 SHA-256 `3eb258fcf9d1ee710c4b30f534e731e7c544bdb4e85454b6ef4cd25158d56e3d`。
- 新适配器 `scripts/research_redlib_cursor.py` 已用 2 页在线冒烟：395 节点、新增 0，回执 SHA-256 `b50075e297d00812ad158e8ad0f91157a23d7c11a8af435c376a098a139dfde7`。

它可作为独立于 GQL 的交叉核验路线，结果仍 `complete=false`，提示约 9165 节点的并集边界不变。不登录、不读用户 Cookie/令牌/profile、不绕验证码、不轮换身份；Redlib 是第三方前端，实例随时可能再次失效。
