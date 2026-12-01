# EveryInfra 授权补全目录（1.6.124）

2026-11-20 从官方公开入口匿名读取目录与文档，原始回执留在 `assets/everyinfra-contract-1.6.124/`：

- `GET https://api.everyinfra.com/api/v1/social/catalog` — HTTP 200，1,287,351 字节，SHA-256 `353b92bc525a94b0a7c2eea9d9bb5878bec1f5cc778536de2af50954f0269b2d`；106 个平台、626 个能力。
- `GET https://everyinfra.com/agents.md` — HTTP 200，12,096 字节，SHA-256 `9c1006440c911b94ae50904fc0774d5b87359a31b53dc9180a681162be984326`。
- `GET https://everyinfra.com/openapi.json` — HTTP 200，798,929 字节，SHA-256 `103b5fabd45fa3ed14cf491907a5909c063ce43082f38996f90e124c3c1d0e98`。

官方合同约定 `Authorization: Bearer <API_KEY>`、`POST https://api.everyinfra.com/api/v1/social`，JSON 体为 `{platform, action, params, mode}`；目录端点本身无需 Key。Failures/empty results 不形成最终扣费，429/503 的处理以官方说明为准；插件不自动重试。

新增 `scripts/research_everyinfra.py`：默认离线读取随包目录，按 32 个命名缺口（31 个已映射、X 关注流明确无端点）规划一次调用；显式 `--send` 才使用用户环境变量 `EVERYINFRA_API_KEY`，密钥不写入文件、参数、命令输出或包，也不读取平台 Cookie/登录态。数组目标按官方说明逐项计费，适配器把数组长度写入 `billed_targets` 提醒成本。

```text
python scripts/research_everyinfra.py --gap xiaohongshu_sub_comments \
  --param 'url=<带xsec_token的公开笔记URL>' --param 'comment_id=<根评论ID>' \
  --output-dir writer/everyinfra-xhs-replies-first
```

确认参数、价格和账户授权后，同一命令加 `--send`。目录中出现的相关能力包括公众号文章搜索/正文/评论/评论回复、视频号搜索/评论、快手评论、抖音评论与回复、小红书评论与子评论、知乎问题评论/评论回复/盐选搜索、豆瓣小组话题、淘宝问大家/评价、京东评价、闲鱼商品详情、Instagram 评论与回复、Facebook 评论、Reddit 评论、TikTok 回复、YouTube 评论、B站评论与弹幕、微博评论回复、X thread 与评论。

目录中没有大众点评、美团、高德、去哪儿、马蜂窝、飞猪、QQ 频道等对应平台，不为这些缺口虚构端点；高德已有独立的 Apify 授权契约。EveryInfra 是付费第三方服务，快照只证明目录字段，不证明账户额度、调用结果或完整树。所有数据 `licensed_route=true`、`anonymous=false`、`complete=false`。
