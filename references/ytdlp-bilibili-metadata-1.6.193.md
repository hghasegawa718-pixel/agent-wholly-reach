# 包内 yt-dlp 的 B站元数据实测（1.6.193）

1.6.192 把官方独立 yt-dlp 放入包内并在 YouTube 上验证。本轮用同一包内二进制读取公开 B站视频 `BV1GJ411x7h7` 的 metadata，命令返回码 0，状态 `metadata_only`，info JSON 17302 字节、SHA-256 `17e036c4a0142e8c9f3fe75375d6bfe442c28d4c859df1946bbc25752818a910`，结果回执 SHA-256 `f08ee8a909396e537cdd6479bfc3996d5155fad6242ebec23ce4a93457d9cc07`。

这确认包内运行时不是只对 YouTube 有效，也能读取 B站公开视频元数据，换机后不再依赖宿主 PATH。没有下载媒体文件、没有读取 Cookie/令牌/profile，也不把元数据获取当成视频语义理解；结果 `complete=false`。