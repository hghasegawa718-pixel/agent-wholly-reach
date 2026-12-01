# X 搜索 RSS 并集至 559（1.6.201）

`nitter.mizuki.st` 在本轮对九个此前未收录账号的匿名 RSS 搜索返回 200：`IBM`、`Oracle`、`Samsung`、`Sony`、`Nintendo`、`Uber`、`Airbnb`、`PayPal`、`Coinbase`。由于适配器单次最多八个查询，分成两份回执，分别得到 146 与 27 个唯一状态，合计 **173 条新状态**。回执 SHA-256 分别为 `6bf47c66271abd80263ef81d715f039611fc1374a5d56491fc88dedc27050b36` 与 `d10226d8bc399891a14b74c5e8ff2f04c9377310c1026d305a1c39456cec20a3`。

九份回执的确定性并集增量依次为 58、20、20、40、58、20、170、146、27，**X 唯一状态达到 559**，并集回执 SHA-256 `6a318a3342190ff2ae5b4d1f07e3e692b7f69f848af1e024ba205ecac04a8195`。这仍是第三方镜像的有界窗口，不声称完整 X 搜索。

不登录、不读 Cookie/令牌/profile、不绕验证码、不轮换身份、无自动重试；所有结果 complete=false。