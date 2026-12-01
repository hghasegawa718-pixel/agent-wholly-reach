# 媒体发现与强制读取接入（1.6.198）

此前“所有视频站必须下载并读取视频，其他平台发现图片/音频/文件也要读取”的规则只在文档中。1.6.198 把它接入回执层：`scripts/research_media_discovery_enforce.py --receipts-dir <回执目录> --output-dir <输出目录>` 扫描有界 JSON 回执中的公开视频页、图片、音频和文件 URL，去重后逐个调用 `research_media_full_read.py` 实际下载、抽帧、抽音轨、读字幕或保存原始字节。

带 `token`、`sign`、`signature`、`xsec_token` 等查询参数的签名 URL 被跳过，且不保存参数值；每个 URL 只请求一次，没有自动重试。每次处理受 `--max-files`、`--max-items`、大小与时长上限约束，所有结果保留原始回执与 SHA-256，仍标 `semantic_review_required=true`、`complete=false`，画面与语义由研究者判断。

实测混合夹具：1 个 B站视频页、1 个公共 PNG、1 个带 token 的签名 URL。扫描得到 2 个可处理候选、1 个签名跳过，两个候选都成功获取：B站视频下载 9617090 字节、抽 2 帧、接触表、5401147 字节音轨；PNG 下载 224566 字节。总回执 SHA-256 `6f14316ceb651dc402d3ca3d62429b71e2d7c4d20d18e37e391d6edf32b49a5f`，视频读取回执 `e6ccdf919d7bea6d3a38c644053a772cec0f725c0bbc5aa410342fcc1ae87017`，图片读取回执 `32ec39400e7df75761dbcf79564b556320739a3fd777ab6b8de59eb27175f889`。签名 URL 的假 token 字符串未写入任何交付文件。

这补齐了强制媒体规则的执行入口，但不把有界下载写成全站全量；视频站点总数、完整评论树和登录态内容仍按各自边界记录。