# 1.6.370 Tumblr 裸帖双排序复核

账本 `tumblr_bare_post` 指向裸 `/post/<id>`；本轮用规范 path `safety/832558375726366720` 读取同一公开帖，并把站内 `apiFetch` 的 `replies` 与 `conversation` 两种 mode 各按 `desc` 和 `asc` 两种 sort 跑满服务端游标。

## 实测

- `replies`：desc 和 asc 各 7 页、`next` 终止，均 240 条唯一回复；站点 `totalReplies` 本轮提示 282（此前 281）。
- `conversation`：desc 和 asc 各 12 页、`next` 终止，均 508 条 notes；其中回复节点仍为 240。
- 四种 mode/sort 组合都无错误页、无下一步游标。结果 `notes_returned=508`、`replies_returned=240`、`reply_count_hint=282`、`complete=false`。
- 回执 `assets/live-receipts-1.6.370/tumblr-two-sort-1836/tumblr-notes-result.json`，SHA-256 `827fd4c0b24f69b51551f2116c259f30ffddb9a2d36fe0bc636e5bdac4edbbc8`。

## 判定

`boundary_confirmed=true`，`complete=false`。双排序得到相同集合，说明剩余 42 条提示回复不是排序方向选错；本轮没有读取用户 Cookie、令牌、浏览器 profile，没有解题、轮换身份或调用付费接口。代理仅作为调用方提供的匿名出口，端点未写入回执。
