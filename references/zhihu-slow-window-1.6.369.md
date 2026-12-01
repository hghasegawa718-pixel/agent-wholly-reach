# 1.6.369 知乎问题慢速请求复核与适配器修复

账本 `zhihu_question_comments` 的问题 `2014397594542040051` 在 1.6.361 读到 420 根 + 422 子 = 842 条，但子评请求大量 403。本轮用 `--pause-seconds 2` 重读，并修复适配器：`research_zhihu_question_answer_corpus.py` 缺少 `import time`，启用节流参数时会直接 `NameError`，现已补上。

## 实测

- 同一问题、同一匿名出口、393 次请求、2 秒节流后仍为 **420 根 + 422 子 = 842 条唯一评论**，提示未给出可闭合总数；`complete=false`。回执 `assets/live-receipts-1.6.369/zhihu-slow-window-1833/result.json`，SHA-256 `bb6ac67e494c7c9e5c1f3f349ce1ddf7f1375c2c9966bae902345b6341173a85`。
- 两个回答中只有 `2014624461714892606` 暴露可读评论；另一回答 0 行。慢速请求没有把子评窗口从 422 条扩大，说明本轮 403 不是简单的请求间隔问题。
- 根评两种公开排序仍各 420 行并到达服务端终点；差额主要是子评端点限制与未暴露的登录态内容。

## 修复

`research_zhihu_question_answer_corpus.py` 的 import 行补齐 `time`，`--pause-seconds` 现在可用；该修复已同步到 DRL 与 AWR 安装树。

## 判定

`boundary_confirmed=true`，`complete=false`。不登录、不读 Cookie/令牌/浏览器 profile，不绕验证码、不轮换身份。代理仅作为调用方提供的匿名出口，端点未写入回执。
