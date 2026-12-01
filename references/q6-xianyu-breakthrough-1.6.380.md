# 闲鱼匿名商品发现边界（1.6.380）

2026-11-24 实测：闲鱼 PC 搜索页在自带浏览器和独立浏览器里都只显示“请先登录，再继续使用”；搜索 MTOP `mtop.taobao.idlemtopsearch.pc.search` 与推荐 API `mtop.taobao.idle.item.web.recommend.list` 匿名调用返回 `RGV587_ERROR::SM` / `FAIL_SYS_USER_VALIDATE`。Jina 公共阅读器对搜索页返回 401 或超时，搜索引擎没有可用的 goofish 单品索引。这些是“检索入口受阻”，不是“闲鱼没有相关商品”。

可用替代路线：已知的公开单品页底部“为你推荐”会匿名渲染同品类商品卡，包含 item ID、标题、价格、想要数与卖家名。`research_xianyu_recommend.py` 用全新无持久化的浏览器上下文读取该区域，`research_xianyu_item_mtop.py` 用站点匿名签发的短时令牌读取单品标题、描述、价格提示、城市、发布时间和图片。两者都不读用户 Cookie、令牌或 profile，不绕验证码，结果均为有界样本，`complete=false`。

```text
python scripts/research_xianyu_recommend.py --item-id 已知商品ID --output-dir 任务目录/receipts/xianyu-recommend
python scripts/research_xianyu_item_mtop.py --item-id 新发现ID --output-dir 任务目录/receipts/item-<ID>
```

商品主图必须实际下载并用 `view_image` 观看，图片能确认外观、屏幕内容和部分系统信息，不能自动证明 CPU/GPU/内存容量；这些仍以单品描述为限。想要数、卖家信用标签与发布时间是平台可见反馈，不等于成交量或完整口碑。私信聊天区要求登录，匿名路线不读取。
