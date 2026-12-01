# Reddit Redlib 代理传播与实例复核（1.6.313）

本轮转向 Reddit。此前记录是直连 `.json` 超时、代理 `.json` 403、15 个 Redlib 实例全部不可用；这台机器上复测确认了前两条，但发现 Redlib 前置站本身在已配置代理下可达。

## 真实适配器缺口

`research_reddit_redlib.py` 有浏览器取数路径，但没有 `--proxy`，`run_browser()` 的任务里也没有 `proxy` 字段。现在显式代理会传给一次性非持久化浏览器，两个新增实例来自官方 `redlib-org/redlib-instances` 当前列表；没有读取 Cookie、令牌、浏览器 profile，也不轮换身份。

## 实测

同一公开帖 `https://www.reddit.com/r/ArtificialInteligence/comments/1khbx7l/`：

- Reddit 官方 `.json`：直连超时；代理仍 HTTP 403 `Blocked`，`old.reddit.com` 同样 403。这条边界没有变化。
- Redlib 实例：`redlib.hbubli.cc`、`redlib.zanity.net`、`redlib.ducks.party` 各返回 **39 条评论**（14 根 + 25 子），站点提示 42；三个实例 returned set 相同。此前“Redlib 全部不可用”的结论只适用于当时的出口与实例集合。
- `safereddit.com` 返回 `Request blocked`；`redlib.tiekoetter.com`、新加入的 `redlib.privadency.com` 与 `redlib.utilibre.org` 返回错误页，0 行，不把错误页写成可用实例。
- 页面没有“加载更多评论”链接；提示 42 与 39 的差仍是站点侧计数或不可见节点，不补写正文。

汇总回执 `assets/live-receipts-1.6.313/reddit-redlib-proxy/reddit-redlib-proxy-result.json` SHA-256 `8ccd5f55aae2abcbbef6d61d9b5eadfa2af8077611b33c5520f818ed287356f7`。结果保持 `complete=false`。
