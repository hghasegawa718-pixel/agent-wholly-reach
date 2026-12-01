# 1.6.156 匿名候选路线边界

本轮逐项联网搜索并匿名实测新候选工具，没有扩大任何平台的已读覆盖。所有回执保持 `complete=false`；平台提示总数只作线索，不代表已读条数。没有登录、读取用户 Cookie/令牌/浏览器 profile、绕验证码、轮换身份或出口。

## Reddit：两个新候选都没有打开评论窗口

- `toolzerhub/reddit-scraper` 的 `about python` 读到 `id=2qh0y`、`weekly_visitors=91709` 和规则；同一固定匿名出口下，`post` 与 `subreddit` 均返回 HTTP 403，输出文件未创建。源码 SHA-256 `5c9309dab3e400f88e065746bbd55a8eab0b28ea001eabe85aa4cb7b61008e82`，LICENSE SHA-256 `aa41dd74bfdfa44da8bb1086066ab0395d199c4ecb7562def22038d860049a2f`。证据：`assets/anonymous-boundaries-1.6.156/reddit-scraper-boundary.json`，SHA-256 `c382d8630f6f0b297d03a1286c7da3bfcb13e52b559776214a403983a8687d41`。
- `curl_cffi` 的 Chrome TLS 指纹没有改变结果：`www.reddit.com/.json`、`api.reddit.com` 和 `/svc/shreddit/` 返回 403；`old.reddit.com/.json` 的 HTTP 200 是 `MagicLinkRegisterStep`/`lor2` 登录外壳 HTML，不是 Listing JSON。三份外壳只保留 SHA-256，不把可能携带站点签发值的正文打包。证据：`assets/anonymous-boundaries-1.6.156/reddit-old-json-boundary.json`，SHA-256 `e7774be4e1ed9b7dc2ad418af2ab7f4367d2fe364eb3cb34be54234f259ab2b8`。

## B站动态：四种排序与更大页大小仍收敛在同一窗口

公开动态 `1256741885056122905`（oid `411665573`）用 `--root-modes 0,1,2,3 --page-sizes 49 --max-root-pages 90` 深跑，结果仍是 1783 个唯一节点、1 条父子边，提示 2125。模式 1 只有两个空页；模式 0/2 各读到 1782 根；模式 3 在第 48 个成功页后遇 HTTPError。该结果排除了“排序选错”这一解释，但不能把 1783/2125 说成全量。边界证据 SHA-256 `6538f414308a002fcc8e00931729995e055cfc8e47aaa3eaa1391879c2e92327`，对应深跑回执 SHA-256 `258157a9c3b4b164de65dcfb415a6d2cf1e5080387c9a2a8639981e4872ea456`。

## 新仓库候选：依赖浏览器、付费 Token 或登录态

证据 `assets/anonymous-boundaries-1.6.156/tool-candidates-boundary.json`，SHA-256 `7718a70db6183bdd8480bf8429ff0cbaa8454f5e5216061f528b032e8d157ddc`。

- `QQChannelMCP` 的所谓 JSON-LD 快速路线仍调用浏览器 `driver.get`，没有新的公开评论 RPC。
- `ks-harvest` 所有能力要求 `GUAIKEI_API_TOKEN`，属于付费授权服务。
- `kuaishou-comment-scraper` 明确从浏览器提取并持久化 Cookie，CDP DOM 才读子评论；根评论 GraphQL 仍是已记录的验证码入口。
- `actor-wechat-scraper` 只重做公众号文章解析与搜狗微信搜索，没有新的评论接口。

## OpenMediaCrawl：源码和 CLI 都要求登录

`Tommyapi/OpenMediaCrawl` 在 Node 26.9.0 下构建成功，但 `xhs auth status` 返回 `logged_in=false`；真实 `xhs comment list` 返回 `AUTH_REQUIRED`。源码把 web 命令默认设为 `auth=required`，文档也明确 web 端除 `auth` 外需要登录。虽然小红书内部有游客设备初始化代码，命令行评论路径不允许匿名调用，不能作为本轮突破。证据：`assets/anonymous-boundaries-1.6.156/openmediacrawl-auth-boundary.json`，SHA-256 `474902e565e5d0bfbeab1d2aab718cb3e5745599dff9842aadd755124cd045c6`。

## 打包边界

`assets/anonymous-boundaries-1.6.156/boundary-index.json` 固定本页五个证据文件的名称、字节数和 SHA-256。回执只含投影、状态码与哈希；站点签发的会话值、Cookie、令牌和浏览器 profile 不进入交付包。
