# 1.6.377：runtime enqueue 字段提醒

- 当前 `research_community.mapped_public_read` 的 READ_WEB_KINDS 只包含 web_run/search/read/extract/verify；`community_search` 这类语义标签即使带 community_platforms 也会 enqueue 失败。逐站检索请使用 kind=`web_run` 加 `community_platforms`。
- `bilibili_comments` payload 必须有 `input` 和 task-local `output_dir`，`pages/limit/timeout` 必须是整数。
- `video_download` 提供 `url` 时不要再给 `platform`；`comment_limit` 必须是整数。
- 这些是 schema 约束，失败时应修正动作形状，不应把平台判为受阻。

## 1.6.378 Q4 实测更正

- 当前 `research_runtime.py enqueue` 对 `web_run` 的 payload 校验不接受 `community_platforms`；1.6.377 里“web_run 加 community_platforms”的说法只适用于 `community_search` 一类顶层结构，实际逐站检索若用 `web_run`，应只放 `search_query/open/response_length`。28 源覆盖回执可以另存为结果文件，不需塞进 payload。
- `tieba_aiotieba` 顶层**必须**有 `community_platforms: ["tieba"]`；payload 支持 `action/input/output_dir/forum/page/limit/comment_limit`，但 `pages` 只在命令行可用，不在 enqueue schema 中。`--forum` 只用于 search，thread 动作传 tid 或 URL 即可；`comment_limit` 超过 50 会触发 aiotieba 警告，按 schema 使用 1..50。
- 用 aiotieba 批量读取主题时，控制台 stdout 可能先出现 `[WARN] [check_rn]` 再输出 JSON；调用方应以脚本写入的 `tieba-aiotieba-envelope.json` 为准，不要把前置 warning 误判为解析失败。
