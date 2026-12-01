# B站弹幕匿名边界（1.6.335）

视频 `BV12VNceDE4R`（cid `28221639909`）的公开弹幕计数为 10971。匿名实时 XML 给出 9600 条、每条都有唯一 dmid；分段 protobuf 读到第 25 段，最后一段为空后停止，共 5098 条消息；并集约 7585 个唯一文本。历史弹幕接口 `x/v2/dm/web/history/seg.so` 对发布日期后 7 天都返回 `code=-101 账号未登录`，因此匿名无法继续。

视频本体已用 yt-dlp 匿名下载 316,821,751 字节，读取 640×360 AV1 视频与 AAC 音轨，抽取 6 帧并直接读图：这是一部手绘/动画风格的“三体春晚”节目。ASR 只有 `[The End]`，画面字幕才是主要语义来源。

这里记录的是接口级边界：`complete=false`、`boundary_confirmed=true`。10971 与 9600 的差额不能写成已读弹幕。

回执：`assets/live-receipts-1.6.335/bilibili-danmaku-boundary-1736/`，SHA-256 见同目录 `manifest.json`。
