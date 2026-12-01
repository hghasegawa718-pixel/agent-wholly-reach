# 视频号评论：客户端抓包与本地 API 路线边界（1.6.388）

本页记录微信视频号原生评论列表的两条新证据，供后续研究避免重复踩坑。它不改变 `comments=[]`、`complete=false` 的验收状态。

## 1. 本机客户端 HTTPS 抓包

用户已在自己的微信客户端打开视频号评论区并滚动。本机 mitmproxy（11.1.3）只观察到：

- `channels.weixin.qq.com/finder-preview/pages/sph` 预览 HTML 1 条；
- `wx.qlogo.cn/finderhead/...` 评论者头像 23 条；
- 评论 CGI 流 0 条，评论正文行 0 条。

回执：`work/ten-questions/q5/receipts/wechat-client-mitm-r1/summary.json`。普通 HTTPS 探针返回 200，证明代理链路当时有效；因此“没有评论请求”不能解释为代理没开，只能说明该轮客户端评论正文没有形成可观测的标准 HTTPS 流。抓包结束后系统代理恢复到 `127.0.0.1:7890`，临时 CA 已删除，mitmdump 已停止。

## 2. 开源客户端本地 API 路线

`ltaoo/wx_channels_download`（MIT）提供 `GET /channels/feed_comment_list`，参数 `oid`、`nid`、`next_marker`、`comment_id`，响应包含 `commentInfo`、`levelTwoComment`、`countInfo`、`lastBuffer`。它注入微信客户端页面并 hook `finderGetCommentDetail` / `finderGetCommentList`，依赖已打开的客户端 socket，不需要研究者另开微信账号，但首次运行会**自动安装根证书并设置系统代理**。这属于系统信任链变更，必须由用户明确授权；本轮只读取官方仓库和文档，没有下载执行、没有装证书、没有改代理。

这条路线与“匿名网页 API”不是一回事。网页端 `get_comment_list` 的 `ServerError` / `Forbidden resource` 仍然是真实边界；客户端本地 API 是另一类需要本机条件的方法。

## 3. 授权补全与闭源工具

- DataXAPI / okdata / Sandbase / SocialDataX 均提供视频号评论与回复的付费接口，已有插件适配器只做规划，`--send` 需要用户自己的 Key。
- `WechatVideoSniffer2.0` 是网盘分发的闭源 exe，需要卡密，未封装、未执行。

## 4. 验收规则

只有响应里出现真实评论行，且字段能绑定到具体视频，才允许把 `comments` 置为非空。完整回复树未验证前继续 `complete=false`。用户撤回登录授权后，不读取 Cookie、令牌或浏览器 profile，不绕验证码，不轮换身份。

本轮检索回执：`work/ten-questions/q5/receipts/wx-channels-download-research-1.6.388/research.json`。
