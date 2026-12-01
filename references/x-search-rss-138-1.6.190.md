# X 搜索 RSS 并集至 138（1.6.190）

`from:GitHub` 与 `from:NASA` 在本轮都返回 HTTP 200 与 20 条 RSS 状态，40 条均为包内此前没有的状态 ID；NASA 在前一轮还是 429，说明限流是暂时状态。本轮回执 SHA-256 `d2ba3a1c3d0b7cd2a04be6c68bc721c6198c69cd86dcc4880077548f79e66aea`。

用确定性并集工具合并四份回执，增量依次为 58、20、20、40，**唯一状态达到 138**，并集回执 SHA-256 `cbcfbde69156abf94b03b3e50beb4e16e9f5e455bfd9c46a5a9769511ffcabae`。这仍是第三方镜像的有界窗口，每次约 20 条、无分页游标扩展，不声称完整 X 搜索。

不登录、不读 Cookie/令牌/profile、不绕验证码、不轮换身份、无自动重试；所有结果 `complete=false`。