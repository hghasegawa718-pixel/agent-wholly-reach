# YouTube Piped 新实例与并集扩窗（1.6.199）

`pipedapi.ducks.party` 的搜索页此前被识别为 Cloudflare 机器人墙，但本轮匿名 GET `/comments/dQw4w9WgXcQ` 返回 200、20 条根评与有效 nextpage，说明 API 端点本身可用。用包内 Piped 树适配器做有界深跑：31 个根页、40 个回复页、1022 个唯一节点，回执 SHA-256 `4adc1ad39167e70c6b264aa04d7b08c859016d2b8910a48ec97b96de5a81d36a`。

与 1.6.170 的 1015 节点基线做确定性并集后达到 **1076 个唯一节点，净增 61**，并集 SHA-256 `f48d18c6edbf0d318551d5fcd6853283f7e7b93d93c3b64773e1abb854a85434`。这仍是有界匿名窗口，视频提示约 246 万条评论，绝不把并集写成完整树。

同轮新增 `research_piped_instance_probe_1199.py`，对 12 个候选 Piped 实例各做一次匿名 GET，只有 `api.piped.private.coffee` 和 `pipedapi.ducks.party` 返回 `COMMENTS_OK`；其余为 404、502 或传输错误。挑战正文只留字节数与 SHA-256，不写入可能带 token 的原始 HTML。探测回执 SHA-256 `4405c75de9e0ad6e2ba8619d66d27d7612bce927c2186202cd56daca098d6a3e`。

没有登录、Cookie、令牌、浏览器 profile、验证码破解、身份轮换或自动重试；所有结果 `complete=false`。