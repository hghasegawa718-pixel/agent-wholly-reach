# X 搜索 RSS 并集至 386 与实例边界（1.6.200）

新实例 `nitter.mie.foundation` 在本轮对八个此前未收录账号的匿名 RSS 搜索全部返回 200：`from:YouTube`、`from:Tesla`、`from:Spotify`、`from:Netflix`、`from:AMD`、`from:Intel`、`from:Disney`、`from:PlayStation`，合计 170 个唯一状态，全部为此前并集未包含。原始回执 SHA-256 `7f50a03c00d6d1fab3cbac4c991afbebe50c9c5bfe3ec437e62dd8e23e4c7494`。

七份回执的确定性并集增量依次为 58、20、20、40、58、20、170，**X 唯一状态达到 386**，并集回执 SHA-256 `e1004e09dec2800b20b7675147831b52e61eb6ebfc6d1dc5817d60bbe5fdf375`。这仍是第三方镜像的有界窗口，每次约 20 条、无分页游标扩展，不声称完整 X 搜索。

同轮新增七实例一次性探测：本轮 `nitter.mie.foundation` 与 `nitter.mizuki.st` 返回 200 且有 20 条 item；`nitter.netbub.com`、`shitter.thepixora.com`、`nitter.privacyredirect.com` 为 403，`nitter.jaydenha.uk`、`nitter.kareem.one` 为 429。挑战正文只留字节数与 SHA-256，不写入可能带 token 的 HTML。探测回执 SHA-256 `21089d68b5a1f9fdfd3805e6833031174e26b6921384373de64ff52fba4357c6`。

没有登录、Cookie、令牌、浏览器 profile、验证码破解、身份轮换或自动重试；所有结果 `complete=false`。