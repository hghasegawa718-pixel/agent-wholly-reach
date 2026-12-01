# X 搜索 RSS 并集至 196（1.6.196）

`from:Microsoft`、`from:Nvidia`、`from:SpaceX` 三种公开查询在本轮均返回 HTTP 200 与 20 条 RSS 状态；按状态 ID 与 1.6.190 的 138 条并集对比，新增 58 条。本轮回执 SHA-256 `51f5ce4744530bd0255177921cc1f784b76e7c43fbea5fd1afebdf736ee6e6ea`。

用确定性并集工具合并五份回执，增量依次为 58、20、20、40、58，**X 唯一状态达到 196**，并集回执 SHA-256 `d783455d2e70e8617e2356a8993ecfdd6a75bec646c6991d95c8bb6841e83f31`。这仍是第三方镜像的有界窗口，每次约 20 条、无分页游标扩展，不声称完整 X 搜索。

不登录、不读 Cookie/令牌/profile、不绕验证码、不轮换身份、无自动重试；所有结果 `complete=false`。