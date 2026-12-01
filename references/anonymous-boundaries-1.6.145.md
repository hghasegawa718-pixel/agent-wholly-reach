# 1.6.145 匿名深树默认与视频号评论边界

本轮只记实测可达范围和接口级边界，不改变“不登录、不读 Cookie/令牌/profile、不绕验证码、不轮换身份”的约束。所有样本仍标 `complete=false`。

## Reddit Arctic Shift 深树默认

`scripts/research_reddit_archive.py` 的 `--limit` 默认由 500 改为 25000，避免复用旧适配器时只拿到浅窗口；并新增不含凭据的 `--proxy`。线上命令：

```text
python scripts/research_reddit_archive.py --url 1y10ss6 --proxy http://127.0.0.1:7890 --timeout 120 --output-dir assets/live-receipts-1.6.145/reddit-arctic-default-tree
```

实测返回 484 个根、2469 个唯一评论节点、1985 个子回复节点、最大深度 14。原始响应 6,064,249 字节，SHA-256 `01fc9ef8c3bc649329c461bea56667956f91973e9cad32af0523347e64710307`。这是公共归档快照的有界读取：归档可能滞后，25000 是接口预算，不是平台总量证明。代理只选择出口，不提供身份或凭据。

此前 1.5.88 已记录显式深树参数，本轮改的是默认值和可复现的匿名代理参数，不把这批读数算作新的平台突破。

## 微信视频号评论入口边界

`scripts/research_wechat_channels_comment_gate.py` 匿名读取公开 sph 预览页与其同域 JS，只检查是否存在评论列表请求。线上目标 `AFWYoXF5Bw`：页面 2,733 字节，SHA-256 `3d29c1e551a1e36ca593c0357776209689228024d894aff9d34450f2cdb1c087`；单个公开 JS 78,398 字节，SHA-256 `25fc73e72d4a26f0b2fe5658578a1774ec4aaf4e41c3f5672ae422d18dedb7da`。

结果：`comment_api_markers_found=[]`，`wechat_comment_handoff_found=true`，命中 `WeixinJSBridge` 与 `openFinderView`；页面有 `commentCountFmt` 计数线索但没有评论节点。公开预览包只调用 `getFeedInfo`，评论按钮走微信原生查看和扫码提示。这个边界说明匿名网页路线读不到评论正文/回复树；不表示登录后的微信客户端也没有评论。

原始页面、JS 与结果回执在 `assets/live-receipts-1.6.145/wechat-channels-comment-gate/`，逐文件哈希见同目录 `manifest.json`。没有保存 Cookie、令牌、签名媒体 URL 或浏览器 profile。

## 继续检索的方向

公开搜索与包目录检索未发现可在匿名前提下读取微信公众号评论、视频号评论、知乎深层评论或小红书完整评论树的可用工具：相关开源项目多要求平台登录态或用户自有 Key，付费数据服务只能按用户授权规划。后续如出现新的免登录端点，应先取得原始回执和 SHA-256，再改适配器；不得据计数提示倒推覆盖率。
