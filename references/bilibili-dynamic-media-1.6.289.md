# B站动态媒体直读 1.6.289

`scripts/research_bilibili_dynamic_media.py` 从公开的 `x/polymer/web-dynamic/v1/detail`
匿名读取一个动态，枚举正文里的图片、视频、文章封面和音乐封面，把媒体原件下载到
输出目录并给每个原件计算 SHA-256。`visual_review` 返回模型可直接 `view_image` 的
绝对路径；OCR 只作补充，画面和音轨信息必须由模型直接读图/读帧获得。

实测回执：

- 图片动态 `1256741885056122905`（MAJOR_TYPE_DRAW）：1 张 1080×1440 PNG，
  原件 610538 字节，SHA-256 `eee93f049b448498ee02816d7d7c5583e6286ef131fcf85b2d8b4cd1fdbbb2b1`。
  模型直接读图得到一加 SUPERVOOC 67W 口袋充、10000 容量、10 月 12 日发布会等信息。
- 视频动态 `1270116370284019812`（MAJOR_TYPE_ARCHIVE）：封面 JPG 与
  `BV1FDWv6bEGe` 的 360p mp4（50434625 字节）均由匿名 yt-dlp 下载成功，
  ffprobe 读到 av1 640×360 + aac 音轨。

不读取 Cookie、令牌或浏览器 profile，不绕验证码，不轮换身份，不自动重试可能
已被受理的请求。专栏 `x/article/view` 在当前出口返回 -509 限流，属于限流状态，
不作为永久边界或成功结果；专栏正文图片下载待接口恢复后再补。所有结果
`complete=false`：媒体是匿名公开窗口内的有界样本，完整性与语义由研究者复核。
