# fetcher.sh 授权补全路线（1.6.165）

`fetcher.sh` 提供 11 个主机、111 个公开 GET 接口，覆盖 Reddit 完整评论树、X 推文回复与搜索、Instagram 评论、TikTok 评论、YouTube 评论等匿名窗口缺口。它无账号、无 OAuth，但每次调用按 USDC x402 计费或通过用户自有的 `bby_live_` 预付密钥计费；本轮匿名 GET 返回 HTTP 402 且带 `payment-required` 挑战。计划与 402 回执 SHA-256 `837d3c066a75c9402c0ade35a5b1657f4b89f57a4ef54a30ab524ea5d0f8f1d8`。

新增 `scripts/research_fetcher_sh.py`，默认只规划，不发认证请求：

```text
python scripts/research_fetcher_sh.py --output-dir <目录> --proxy <匿名代理> --refresh-catalog --probe --endpoint reddit_post_comments --params-json '{"id":"1xtzyoo"}'
```

`--refresh-catalog` 只读取公开目录与价格页并保存哈希；`--probe` 只记录 402 挑战、不尝试付款。计划列出 9 条针对已知缺口的路由及其公开标价。只有用户明确授权并提供自己的付款能力时，才可用 `--send`；密钥只从环境变量 `FETCHER_SH_API_KEY` 读取，不打印、不写回执、不打包，响应正文本身属于付费授权数据，不冒充匿名结果。

这不是匿名突破，也不会改变现有 `complete=false` 的有界样本；它给用户自有许可路线一个明确、可审计的出口。
