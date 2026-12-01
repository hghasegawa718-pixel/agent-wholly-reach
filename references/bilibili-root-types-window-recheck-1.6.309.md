# B站根评论类型、动态解析与有界窗口复核（1.6.309）

本轮继续 B站。上一轮留下的三个待复核窗口全部重新实测，并修掉两个会使读数偏小的适配器问题。

## 根评论类型误用

`research_bilibili_dynamic_tree_full.py` 此前把 `--comment-type 11` 只用于子回复，根评论仍通过 `read_root_page` 的默认 `type=1` 请求。探针 `probe-dynamic-root-types-result.json` 显示同一 OID `415253806` 下：type=1 返回 12 个根、提示 26；type=11 返回 25 个首屏根、提示 244，二者不是同一批 rpid。现在 `page_params`/`read_root_page` 接受可选 `reply_type`，动态树同时读取 type=1 和 type=11，并在每个根上记录 `root_type`，子节点按各自类型展开。

修复后回执 `assets/live-receipts-1.6.309/dynamic-tree-full-fixed-415253806/bilibili-dynamic-tree-full-result.json` SHA-256 `d644aa418f1662b39e31555c1be86082a92818833f8fb4db9f608711f78d5d41`：`roots_by_type={"1":12,"11":163}`，共 175 根；声明子回复 90、实读 90、`children_complete=true`，总 265 节点。仍标 `complete=false`，站点提示不是覆盖证明。

## 动态 ID 解析

`research_bilibili_dynamic_window_recheck.py` 原来把 `--dynamic-id` 只写进回执，请求目标始终取默认 `--oid`，容易把不同目标读成同一组。现在省略 `--oid` 时通过公开 `web-dynamic/v1/detail` 解析 `comment_id_str` 与 `comment_type`，只使用普通匿名请求，短 UA 可避开该详情入口的 -352；显式 `--oid` 仍优先。解析回执 `assets/live-receipts-1.6.309/dynamic-window-resolved2-1256741885056122905/dynamic-window-recheck-result.json` SHA-256 `0d91f5b420c9ce6a99d95399c7c9181783ba548798c0c76acd8f66d45c7e5f5c`，目标正确解析为 oid 411665573、reply_type 11。

## 三个窗口的当轮读数

- 历史动态 `1256741885056122905` / oid `411665573`：普通匿名游标 71 页走完，1783 个唯一根，站点提示 2125；站点签发的匿名访客窗口只有 4 个根。回执 SHA-256 `122171d9b378e154b714998908fbb5470f529abc68364b18a6cb63ab1846e6cc`。1.6.300 曾观测到 0 根，本轮又恢复可读，说明可见性按轮变化，历史覆盖不能直接复用。
- 当前动态 `415253806`：普通匿名游标 163 根、提示 244，访客窗口 3 根；回执 SHA-256 `8c95ca1df5afe27c08fea50949d1ed23992b820238b4373fd58f17e4d56bf3eb`。
- 视频 `av117629809328977`：双游标仍读到 187 根、231 个楼号子节点、238 个页码子节点，其中页码独有 7，并集 425 节点；提示 433，回执 SHA-256 `e71330085a058764ab2fb77d4107e62592e5997543c7f9f5c23a8c7fefb50bf5`。

## 缺口根与弹幕

`324267650736` 声明「共1条回复」，此前 22 种匿名请求形状均为 0 行。本轮 REA 浏览器场景 `evidence_id=ev_f6e9440b4798843c751f36c20b20f1e90828af20505c537cce980ed4a502f2fe` 达到 400 事件预算，网络覆盖不完整，不能据此声称全站没有别的请求。另用无用户 profile 的 Playwright 桌面页与移动页实测：桌面只出现 `reply/subject/description` 与 `reply/wbi/main` 根级请求，未挂载「共1条回复」控件；移动页没有评论列表。汇总回执 `assets/live-receipts-1.6.309/browser-gap-receipts/bilibili-gap-root-browser-boundary-result.json` SHA-256 `e7269a5c68032d8b35ccffcb2d1a373352563ee4937216b52f35587607d1d978`。这条隐藏子回复仍不在匿名可读窗口，不伪造正文。

弹幕 `BV12VNceDE4R` 用 WBI 分段加一次明确 APP 降级重跑：23 段全部读到，5337 条消息、4591 个唯一文本；本轮没有触发 -352，第 24 段三个入口均为 HTTP 304 且超出按时长推算的 23 段。回执 SHA-256 `d8c4fb4b56e6b67db48b7d99a67b63df2ee733d1b5bd5ac4a70c9ce7ba728349`。提示 12324 仍不是覆盖数。

全程未登录，不读取用户 Cookie 值、令牌或浏览器 profile，不绕验证码，不轮换身份，不调用付费服务；所有结果保持 `complete=false`。
