# X/Nitter 回执中的公开图片与视频读取（1.6.231）

Nitter XML 回执里仍保留公开 `pbs.twimg.com` 图片和 `video.twimg.com` 视频 URL。强制媒体读取器从两份 XML 中各取 5 个媒体文件，并从同一 XML 抽出两个视频 URL 组成最小文本回执，确保视频不会被前面的图片候选挤掉。10 张图片与两段视频的 contact sheet/抽帧均已由模型逐张查看。

内容包括 Seer 论文首页、Qwen 模型能力对比漫画、免费模型列表、房贷计算器界面、Hugging Face 模型页，以及 @Tesla_Optimus_K、Oracle 与 ChatGPT 资格说明图片。两段视频都是 ActualAnal 的“Top Remote Hiring Companies (Last 24 Hours)”榜单，画面基本相同，均无音轨。逐图描述、URL 与 SHA-256 见 `assets/live-receipts-1.6.231/x-nitter-media-16231/semantic-observation.json`。三组媒体发现结果 SHA-256：`ee1fbf46de2cf9f821cbd4d417a48f910a80c170af42f69f6aa30bf04a9d3662`、`0b65a870cf4e5ca6503bb4add0f28e7c809ca70a92421f960af25676b164774d`、`4f7e6c709c62b244fdb93376664426377baadc905a66b6458bde83986a0921f5`。

## 边界

- 10 张图片与 2 段视频是两份 Nitter XML 回执的有界样本，不是账号、话题或时间线的全量媒体。
- 两段视频画面近似重复，不把它们当成两个独立事件或独立数据源。
- 视频没有音轨，不能从音频补充语义。
- 不登录、不读 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份、不做付费调用；`complete=false`。

## 用法

```text
python scripts/research_media_discovery_enforce.py --receipts-dir <receipt-dir> --output-dir <out> --proxy http://127.0.0.1:7890 --max-items 5
```
