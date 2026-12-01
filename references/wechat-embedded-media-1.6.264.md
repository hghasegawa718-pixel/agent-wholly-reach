# 微信公众号文章内嵌媒体读取（1.6.264）

本页补充 [wechat-index-body-1.6.261](wechat-index-body-1.6.261.md) 与 [wechat-comment-cache-boundary-1.6.263](wechat-comment-cache-boundary-1.6.263.md)。评论接口仍匿名关闭；这里解决的是同一篇公开文章里的图片、音频、视频、附件没有被交给模型读的问题。

## 改动

`research_wechat_index_body.py` 现在除了 `#js_content` 正文，还会从文章 HTML 抽取：

- `img[data-src]` / `img[src]`，包含 `mmbiz.qpic.cn` 与 `mmecoa.qpic.cn` 的 `wx_fmt` 图片；
- `video` / `audio` / `source` / `iframe` / `embed` 的 `src` 或 `data-src`；
- `data-url` / `data-video-src` / `data-cover` 属性；
- 指向 pdf、doc、xls、ppt、压缩包等文件的链接。

抽取时去掉 token/signature/key 一类查询参数，按 URL 去重，单篇最多 100 条，写入 `articles/article-NN.media.json`，并在总回执中记录 `media_url_count`。随后照常运行 `research_media_discovery_enforce.py`，它会把这些 URL 交给 `research_media_full_read.py`，实际下载并生成 model-ready 的 `visual_review.images[].absolute_path`。

## 本轮实测

查询“人工智能”：Sogou 10 条元数据、Baidu 解析 10 篇文章、10 篇正文可读，共抽取 **128 个媒体 URL**。对前 12 项运行媒体强制读取：发现 185 个候选、处理 12 个、取得 12 个，全部生成可查看的原图路径。随机打开其中一张原图，看到的是文章配图（绿色亭子和湖面），图像内容由模型直接读取，不把 OCR 当结论。

这份证据只证明“媒体 URL 被保存下来且原图可交给模型看”，不证明这 10 篇文章里有评论截图，也不把媒体数量写成完整覆盖。`complete` 仍为 false。

## 使用顺序

1. `research_wechat_index_body.py --query ... --output-dir ...`
2. `research_media_discovery_enforce.py --receipts-dir <上一步目录> --output-dir <新目录>`
3. 对 `visual_review.images[].absolute_path` 逐张调用 `view_image`；视频看帧和音轨，字幕按文本读。

不读取用户 Cookie、令牌或浏览器 profile；签名 URL 直接跳过；不绕验证码，不做身份轮换。
