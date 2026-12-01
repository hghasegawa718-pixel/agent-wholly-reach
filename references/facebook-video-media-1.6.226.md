# 1.6.226 Facebook 公开视频实际下载与读取

本轮给 `research_video_ytdlp.py` 增加匿名 Facebook 视频入口：`facebook.com`、`fb.watch`、`/watch/?v=`、`/reel/<id>/` 和带 slug 的 `/<page>/videos/<slug>/<id>/` 都走同一套有界媒体读取。没有读取用户 Cookie、登录态、令牌或浏览器 profile，没有绕验证码，也没有轮换身份。

## 实测突破

| 证据 | SHA-256 | 内容 |
| --- | --- | --- |
| `ytdlp-result.json` | `47a746c3ef75405c1ebe1b5a5af5d3b46ec97d3ae7b2d770052f5372de87d9f4` | Friends of NASA 公开视频下载成功：mp4 15,021,680 字节、104 秒、1920×1080 AV1 + AAC、英文字幕、197 次浏览提示。 |
| `1342213458040914.mp4` | `129044ac4814bd48985e139af0b08732e0e128d3600800446e99d8ff8f97c5e0` | 实际视频原件。 |
| `media-full-read-result.json` | `32c821b900e587f576a0add7f0d492a9100cbefe3890c5c6eac6a04c03b1b2a0` | 9 帧、contact sheet、AAC 音轨、ASR 与文本旁证齐全，`complete=false`。 |
| `contact-sheet.jpg` | `e337269aa772c9bfef11f2bfef69876d921bbe8caf5f406f5ae4dec2adff956d` | 模型直接观看的帧总览。 |
| `transcript.txt` | `be62ac61c5258350f07b44af6d348800ced6a45b553243581f3b2744edebe271` | 本地音轨转写样本。 |
| `post-boundary-ytdlp-result.json` | `5428c133ea4868180a80abfcca072a358c373c61e53ea075c6f545c138c3cb05` | 纯 `/posts/<id>` 页面边界：`Cannot parse data`，不能把帖子页当成视频页。 |

研究代理已经直接查看 contact sheet：画面依次出现 1971 年月面车、深空探测器、2017 年火星地表、2022 年空间站画面、2027 年土星环、NASA 标识等时间线蒙太奇。字幕/音轨文本提到第一张来自另一颗行星的照片、登月承诺、旅行者星际飞行、火星进入与 James Webb 回到宇宙诞生的叙述。这些是对已下载媒体的直接观察，不是从标题推断。

## 使用

```text
python scripts/research_video_ytdlp.py --output-dir <dir> --url "<公开 Facebook 视频URL>" --mode video --quality 360 --max-filesize 40M --max-duration-seconds 180 --proxy http://<host>:<port>
python scripts/research_media_full_read.py --url "<同一URL>" --local-file <已下载mp4> --output-dir <dir> --frame-count 9 --asr-seconds 60
```

`--local-file` 只重读本轮已保存字节，避免重复下载。视频站点的媒体必须实际取得并交给模型观看；字幕和 OCR 只作文本旁证。帖子页失败原因、失败命令与成功回执分别保存；结果仍是公开可见的有界样本，不宣称 Facebook 评论或反应树完整。

