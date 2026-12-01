# 知乎圈子 / 盐选 / Ring：匿名可达路线与边界（1.6.338）

本轮只做匿名访问：不登录、不读 Cookie、令牌或浏览器 profile，不绕验证码，不轮换身份。每个入口都保留原始响应字节和 SHA-256；公开窗口是有界的，`complete` 保持 `false`，不把提示总数写成覆盖。

## 新开的匿名路线

1. **盐选榜单目录**：`https://api.zhihu.com/market/rank_list?type=hottest|newest&sku_type=salt_all&limit=100&offset=N` 匿名返回 200 JSON。`hottest` 提示 total=200，`newest` 提示 total=195；按 `paging.is_end` 翻完后去重得到 145 个 `sku_id`。原始四页与并集保存在 `assets/live-receipts-1.6.338/zhihu-salt-market-1754/catalog/`。这是目录级证据，不代表读到付费正文。
2. **盐选章节清单**：`https://api.zhihu.com/remix/well/<business_id>/catalog?offset=0&limit=100&order_by=global_idx`。实测业务 ID `1254411186227429376` 返回 `totals=11` 且正好 11 节，`section_list_complete=true`；每节带 `title / is_free / is_locked / section_ownership_type / like_count / manuscript_url`，其中 free、try、locked 的区分是接口字段，不是推测；本专栏实测只出现 free 与 try。正文 `content_complete=false`。
3. **音频盐选专栏**：`https://api.zhihu.com/remix/albums/<album_id>`。实测 `1159856000562819072` 返回 22 轨，含标题、时长、大小、md5 和签名音频地址。适配器只下载 `is_free=true` 的轨：首轨 MP4/MP3 实际下载 2,412,943 字节，SHA-256 `25e2e5312862ee911d7025074e9b60acb513be391da8f138f6abddc0c4200b8d`，ffprobe 读出 mp3 / 44100 Hz / mono / 301.56 秒，并生成画面可核对的字节哈希。付费轨只登记元数据，保留 `paid_tracks_metadata_only=true`。

命令示例：

```text
python scripts/research_zhihu_salt_market.py --mode catalog --output-dir <目录>
python scripts/research_zhihu_salt_market.py --mode sections --business-id 1254411186227429376 --output-dir <目录>
python scripts/research_zhihu_salt_market.py --mode album --album-id 1159856000562819072 --max-free-tracks 2 --output-dir <目录>
```

`--proxy` 只在调用者明确给出时使用；默认忽略宿主环境变量，避免隐式改变出口。Jina 入口若出现 `ConnectTimeout`，由调用者显式传入本机已配置代理，不能把超时写成接口不存在。

## 已确认的边界

- **圈子**：`https://www.zhihu.com/circle/<id>` 返回 404 空页，Jina 读同一路径也是 404，`/api/v4/circles/<id>` 返回 404（69 字节）。公开搜索结果显示知乎圈子在 2023 年下线，合规内容转为话题；当前匿名路径没有可读取的圈子内容。原始回执见 `boundary/circle_api_404.txt` 与 `boundary/circle_jina_404.txt`。
- **Ring**：`/ring/<id>`、`/ring/host/<id>`、`/ring-feeds` 都 302 到 `/signin`（46 KB 登录页）；`https://api.zhihu.com/openapi/ring/detail?ring_id=...` 返回 401，`{"code":101,"name":"AuthenticationError","message":"token not exist"}`。公开 Ring 内容无法匿名读取，OpenAPI 需要开发者 token。
- **盐选正文**：`/market/paid_column/<id>/section/<id>` 返回反自动化 403（`zh-zse-ck`）；`market/manuscript` 与多个 api 变体返回 404；Jina 访问该路径落入 `unhuman` 验证页。章节清单里 try/locked 的正文不伪造，记为 `content_complete=false`。
- **不再重复**：`api.zhihu.com` 的公开市场/专辑接口可用，但 `www.zhihu.com` 的页面与部分 `api/v4` 路径会触发 403 或 404；不要把两者混为同一个入口。

## 覆盖判定

| 范围 | 结果 | 标记 |
| --- | --- | --- |
| 盐选榜单目录 | 145 唯一 sku，提示 200/195 | `complete=false` |
| 单专栏章节清单 | 11/11 节 | `section_list_complete=true` |
| 盐选正文与试读 | 匿名不可读 | `content_complete=false` |
| 音频免费轨 | 1 轨实际下载并 ffprobe 读取 | `complete=false` |
| 付费轨 | 仅元数据 | `paid_tracks_metadata_only=true` |
| 圈子 / Ring | 下线或必须登录 | `boundary_confirmed=true`, `complete=false` |

原始清单：`assets/live-receipts-1.6.338/zhihu-salt-market-1754/manifest.json`，SHA-256 `698415f699f74bbd7ab95f6c570f8f300dd952080b772d6efea8852f9ab5ee99`。
