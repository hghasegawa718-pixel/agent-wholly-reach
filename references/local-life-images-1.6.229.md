# 本地生活与游记图片的匿名读取（1.6.229）

媒体读取器此前只给图片请求发送 `User-Agent`，豆瓣 `doubanio.com` 直接返回 HTTP 418。实测同一图片带 `Referer: https://www.douban.com/` 后返回 200。1.6.229 为 `research_media_full_read.py` 增加公开来源页映射：豆瓣、知乎、微博、小红书、QQ、京东、携程、马蜂窝、大众点评/美团、淘宝、X、Facebook、TikTok、抖音的图片 CDN 各使用其站点来源页；其他域名使用自身 origin 作为来源页。映射只含公开站点根路径，不含 Cookie、令牌或账号信息。

本轮对三份既有回执各取 4 张图片：豆瓣小组 4 张（首次 418 边界保留，重跑后 4 张成功）、携程游记 4 张、马蜂窝游记 4 张，共 12 张，全部由模型逐张 `view_image` 查看。内容包括豆瓣小组缩略图、成都 IFS 熊猫、室内楼梯和亲子游记/动物园照片。逐图描述与 SHA-256 见 `assets/live-receipts-1.6.229/local-life-images-16229/semantic-observation.json`。三组媒体发现结果 SHA-256：`2342a5823a7576502faa8ff6f0aa7d1397812c844d10e9d083f4db07cda41d34`、`9941c4581ee8454c9c8228528e36a64e999a8adc4716ff7a19b3ae631ac7242b`、`74bb8f96a5e864919537879e509a24fe05109e95604ccfdc98acc68b5034e6e1`。

## 边界

- 每组 4 张是单份回执的有界样本，不是全量小组主题或游记图集。
- 豆瓣首次 418 的原始回执保留，来源页修复后的成功回执另存，不能把失败写成成功。
- 不登录、不读 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份、不做付费调用；结果保持 `complete=false`。
- 来源页映射只改变普通浏览器会发送的 Referer，不提供登录态。

修复后媒体读取器 SHA-256：`ad2390bb42b65d08a3ac7e3b5d08ac756abb1c5ffcf3c699bfa79095f78c4945`。回归测试 `tests/test_media_full_read_referer_16229.py` 覆盖豆瓣来源页与默认 origin 来源页。

## 用法

```text
python scripts/research_media_full_read.py --url <public-image-url> --output-dir <out> --proxy http://127.0.0.1:7890
```
