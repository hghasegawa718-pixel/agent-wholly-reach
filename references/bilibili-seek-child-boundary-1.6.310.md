# B站锚点定位后的子回复边界（1.6.310）

本轮继续只查 B站缺口根 `324267650736`（视频 `av117629809328977` / `BV1izsg6XELY`，文本「脱口秀啊」）。上一轮只确认页面未挂载控件；这一轮找到官方页面的真实取数链路，并把它逐一实测完。

## 已确认的官方链路

- 从 45 个动态资源里筛出唯一命中脚本 `https://s1.hdslb.com/bfs/seed/jinkela/commentpc/bili-comments.js`，缓存 SHA-256 `e6979a177cf723cda81e...`（完整值见回执 `sources.official_js`）。脚本中根评用 `/x/v2/reply/wbi/main`，子回复组件 `getList()` 只用 `/x/v2/reply/reply`，参数为 `oid/type/root/ps/pn`；没有第二个取子回复的路径。
- 锚点 `https://www.bilibili.com/video/BV1izsg6XELY/#reply324267650736` 会让页面主动把 `seek_rpid=324267650736` 送进 WBI 根请求，目标根评进入首屏。因此不是定位失败。
- Shadow DOM 中确实有 `bili-comment-replies-renderer`，`data.rpid_str` 为目标根，`rcount=1`，`#view-more` 文案「共1条回复，点击查看」。DOM 点击与 UI 点击都没有产生新请求；直接调用该组件的 `getList()` 后，页面按官方参数发出 `/x/v2/reply/reply?oid=117629809328977&type=1&root=324267650736&ps=10&pn=1`，响应 HTTP 200 / `code=0` / `replies=[]`。因此也不是没点入口。

## 匿名实测矩阵

- 页面上下文 10 种形状（`probe-gap-matrix2.json`）与不带浏览器推导的 8 种形状（`probe-gap-final-matrix.json`）合计 18 种，包含 `ps=20/49`、`pn=0/2`、`sort=0/1/2`、`plat=2`、`mobi_app=web`、`nohot=1`、`seek_rpid`、`cm_from_track_id`、`mode=3`、`parent`、`type=11`、`oid=root`、旧版 `/x/v2/reply`、`reply/detail` 的 `next` 与 `pagination_str`。所有能返回的请求都是 HTTP 200 且 `code=0`，子回复行数全部为 0；参数非法的组合返回 -404/-400，没有给出可用正文。
- H5 纯评论区 `https://www.bilibili.com/h5/comment/sub?oid=117629809328977&pageType=1&root=324267650736` 请求 `/x/v2/reply/detail?...&root=324267650736`，HTTP 200 / `code=0`，`data.root.rcount=0`、`replies=[]`、`cursor.is_end=true`，`FoldRpids=null`。页面文本是「暂无评论」。
- `/x/v2/reply/jump?jsonp=jsonp&rpid=324267650736&oid=117629809328977&type=1` HTTP 200 / `code=0`，返回 20 条上下文评论，目标根评出现在其中且 `rcount=1`，但 `root=324267650736` 的子回复行数为 0。

## 对照实验

同一条视频、同一时刻、完全相同的匿名方法，另外三个根评：

| 根 rpid | WBI 声明子回复 | `reply/reply` 实读 | H5 detail rcount | H5 detail 实读 |
| --- | ---: | ---: | ---: | ---: |
| 320477093217 | 9 | 9 | 9 | 9 |
| 324267085392 | 5 | 5 | 5 | 5 |
| 320473667777 | 9 | 9 | 8 | 8 |

这说明匿名接口能正常按 `rcount` 读出子回复；缺口根的「共1条回复」与所有官方子回复数据源不一致。当前可说明的结论是站点侧计数残留或子节点不可见，不是本插件缺少接口、签名或点击动作。那条子回复的正文没有匿名可读证据，仍标 `complete=false`，不得用主评文本、模型推测或站点计数补写。

## 保留原则

本轮没有登录、没有读取 Cookie 值或令牌、没有读取用户浏览器 profile、没有绕验证码、没有轮换身份、没有调用付费服务；锚点页与脚本缓存只用于定位公开接口，交付物不含认证头。原始探针保留哈希与脱敏链接，汇总回执 `assets/live-receipts-1.6.310/bilibili-seek-child-boundary/bilibili-seek-child-boundary-result.json` SHA-256 `6c005245b3e669c96d77d716fc282716d917663feb9c7da0dee3841e6174453e`。
