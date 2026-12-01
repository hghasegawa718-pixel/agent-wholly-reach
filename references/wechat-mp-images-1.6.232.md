# 微信公众号正文图片的匿名读取（1.6.232）

微信公众号文章 HTML 中的正文图片多为 `mmbiz.qpic.cn/.../0?wx_fmt=jpeg` 形式，路径没有文件扩展名，且原始 HTML 里带 `\x22`、`\x26quot;`、`\/` 等转义。1.6.232 修了两处实际阻断：

1. `research_media_discovery_enforce.py` 识别 `qpic.cn`/`mmbiz.qpic.cn` 的 `wx_fmt` 查询参数为直接媒体；
2. `research_media_full_read.py` 的 `is_image_url()` 同样识别 `wx_fmt`，避免把图片误交给 yt-dlp。

清洗后的 4 张 `mmbiz.qpic.cn` 图片匿名下载成功并逐张查看：数据讲堂封面、贵阳市大数据局头像、甲秀楼插画，以及一张 22×22 无信息小图。逐图描述与 SHA-256 见 `assets/live-receipts-1.6.232/wechat-mp-images-16232/semantic-observation.json`。成功媒体发现结果 SHA-256 `c3fafa8a0bd0fee38df24d1ff1dec94d35d5b177ca9d2708dc7a61b1cb81abb5`；此前误选、0 发现和 0 获取的回执均保留在同一目录下，不把失败写成成功。

发现器 SHA-256：`45efe3c8d917fb7c7ab6c64bb8a21b06f7eb58f85e0c7895baa2a255151756ec`。1.6.232 当时读取器 SHA-256：`ad2390bb42b65d08a3ac7e3b5d08ac756abb1c5ffcf3c699bfa79095f78c4945`；1.6.307 增加 `--local-file` 后当前读取器 SHA-256：`fecac638447b35e11c4d4ab564ed28fb165ef49884c3289f43523961fffc6099`。回归测试覆盖 `wx_fmt` 识别与原有图片/非媒体判断。

## 边界

- 4 张图片是单篇回执的有界样本，不是该公众号或全站图片全集。
- 22×22 图片没有可辨内容，按无信息样本保留。
- 不登录、不读 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份、不做付费调用；`complete=false`。
