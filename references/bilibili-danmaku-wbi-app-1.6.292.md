# B站弹幕 WBI/APP 分段降级 1.6.292

`scripts/research_bilibili_danmaku_wbi_app.py` 逐段读取公开弹幕。每段先请求
WBI 入口 `/x/v2/dm/wbi/web/seg.so`；服务端返回 JSON `-352` 时，针对同一段改用
公开 APP 入口 `/x/v2/dm/list/seg.so` 一次；两者都失败才看普通入口。每次尝试的原始
字节都保存并计算 SHA-256，`-352` 不会被当作空段。没有自动重试、浏览器、登录、
Cookie/令牌值、浏览器 profile、验证码绕过或身份轮换。

实测 `BV12VNceDE4R`（cid `28221639909`，时长 8138 秒）按 360 秒分为 23 段，
23 段全部读到，按 protobuf 消息字节去重得到 5337 条消息、4591 个唯一文本；
视频接口提示 `danmaku=12324`，适配器明确写 `hint_is_not_coverage=true`。
上一轮直接入口只读到 16 段、4168 条消息，第 17 段被 `-352` 拦住。降级入口
把这轮可见窗口扩展到 23 段。第 24 段不在 8138 秒视频的预期范围内。

回执 `assets/live-receipts-1.6.292/bilibili-danmaku-wbi-app/bilibili-danmaku-wbi-app-result.json`。
WBI/APP/普通入口的对照与边界留在 `assets/live-receipts-1.6.292/` 下对应目录。

`complete=false`：分段是匿名公开窗口，提示数不等于覆盖数；BAS/互动命令仍需
`research_bilibili_all_layers.py` 从 DmWebViewReply 元数据专包读取，不能从普通
分段推断其不存在。
