# Tumblr 公开帖图片实际读取（1.6.254）

公开规范路径 `https://www.tumblr.com/staff/832577330595643392` 用 `research_tumblr_post_media.py` 匿名读取公开 DOM 图片，下载 4 张并交给媒体读取器。固定出口 `http://127.0.0.1:7890`，无登录、Cookie、令牌、浏览器 profile、验证码绕过或身份轮换。四张 `image-view` 均经 `view_image` 读取。

画面：read-0 是深蓝渐变上的彩色 Tumblr 徽标；read-1 是白色界面局部与书签/分享图标；read-2 是深蓝底白字 “tumblr staff” 标题卡；read-3 是一名穿红色 “BETTS” T 恤、挂墨镜的男子在室外车辆旁的小照片。只描述可见内容，不识别人物身份，也不推断地点或事件。这个帖子的图片里只有一张人物照，其余是站点徽标、UI 与标题卡。

只读取当前 DOM 中出现的 4 张图片，`complete=false`；规范路径可用不代表私有博客或裸 `/post/<id>` 路径可用。

## 回执

- `assets/live-receipts-1.6.254/tumblr-images-1654/tumblr-post-media-result.json` SHA-256 `2de3f99be3b55c78509f1e7bd5ecc10b246b81417a4fc0fb96e10bbf6262fa2e`
- `assets/live-receipts-1.6.254/tumblr-images-1654/browser-bridge-stdout.json` SHA-256 `59e19f09711ef3ecb800dfbc5c7bccf97f4e2613f4cc38253726c9720f7e729a`
- `assets/live-receipts-1.6.254/tumblr-images-1654/read-0/image-view.png` SHA-256 `f85193dc8a32a130601ae74005761a5f22bdd71e9f7dbf98117c34de66467925`
- `assets/live-receipts-1.6.254/tumblr-images-1654/read-1/image-view.gif` SHA-256 `4bb80080ab88d45adb701fbfdc1c753a00706c68082fe403ad690daf55eddd5a`
- `assets/live-receipts-1.6.254/tumblr-images-1654/read-2/image-view.png` SHA-256 `9baa5787a8f9b65a5a1c149a682d04ff573201a8a31c6310a118e137b6472a25`
- `assets/live-receipts-1.6.254/tumblr-images-1654/read-3/image-view.png` SHA-256 `7ce2ed6adc5eacb278d827b20403abd69974f8152ebf8b8a1d480e1fbe2e545d`
- `assets/live-receipts-1.6.254/tumblr-images-1654/visual-review-1654.md` SHA-256 `eed8ec6955ee470ef92225409b85de22a88cd45da9de6204027f65eec21d6ea4`
