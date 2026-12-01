# 1.6.316 Reddit 39/42 缺口由公开归档窗口闭合

上一轮 Redlib 三个实例都只读到 39 条评论，站点提示 42，剩余 3 条被记为匿名窗口边界。本轮用同一公开帖 `https://www.reddit.com/r/ArtificialInteligence/comments/1khbx7l/` 复核 Arctic Shift 公开归档的时间窗适配器，发现它按 ID 去重后读到 **42** 条，正好补上那 3 条。

## 实测

`research_reddit_arctic_window.py` 以 `link_id=t3_1khbx7l` 双向走时间窗，6 页读到 170 行、去重 42 条；归档元数据接口的 `num_comments` 提示 40，不是覆盖上限。用 `--union-receipt` 并入上一轮 Redlib 39 条回执后：

- prior 39，归档窗口 42，并集 **42**，新增 3 条；
- Arctic 独有 3 条，Redlib 独有 0 条，说明上一轮缺的 3 条确实在这份公开归档里；
- 双向都因 `stagnant` 停止，原始 6 页 gzip 响应与哈希同目录留存。

回执：`assets/live-receipts-1.6.316/reddit-arctic-union/reddit-arctic-window-result.json` SHA-256 `63a6c9e8375099a0c28e6380883c1c3d2234f64c505db09d836aca09a9a93d44`。

## 顺带修复

`research_reddit_arctic_window.py` 的嵌套 `read_page()` 修改外层 `last_page_error` 时缺少 `nonlocal`，导致错误停止原因可能留在内层。本轮补上声明并保留离线检查。

## 边界

- Arctic Shift 是公开归档快照，不等于实时 Reddit 全量树；结果仍是 `complete=false`。
- 归档自己的 `num_comments=40` 与 Redlib 的提示 42 都是线索，覆盖来自实际去重后的 42 条正文。
- 不登录、不读 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份、不做付费调用。
