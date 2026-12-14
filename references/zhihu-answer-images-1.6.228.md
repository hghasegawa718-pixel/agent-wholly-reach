# 知乎文本回执中的公开图片强制读取（1.6.228）

`research_media_discovery_enforce.py` 负责扫描有界回执中的公开媒体 URL，并逐个调用 `research_media_full_read.py` 下载和生成模型可见路径。1.6.228 修复了一个实际阻断：非 JSON 回执（`.txt/.md/.html`）在 `discover()` 中被当作 `(value, context_key)` 元组读取，导致 `ValueError: too many values to unpack`。现在文本回执作为 `(text, "")`：https://picx.zhimg.com 等公开图片可以进入下载与查看闭环。

本轮用 `boundary-receipts-1.6.75/zhihu_answer_jina.txt` 做有界实测：扫描 1 个文本回执、发现 6 个候选，其中 5 个图片匿名下载成功，1 个知乎答案页 URL 不是媒体并保留为失败边界。5 张图片均已由模型逐张 `view_image` 查看，内容包括盐选专栏卡片、直播预告、活动海报和跑鞋展板；逐图描述与 SHA-256 见 `assets/live-receipts-1.6.228/zhihu-answer-images-16228/semantic-observation.json`。媒体发现结果 SHA-256 `93feb746cc5a837c286e6829f53472cab4045c5e50406a8eb1259373c1a00cd6`。

## 边界

- 这是单份回执的 5 张图片样本，不是该答案、作者或知乎全站图片的全量集合。
- 盐选专栏的付费正文没有打开、购买或绕过；只读到公开卡片上显示的价格、评分和标题。
- 扫描器跳过敏感查询参数；有界样本的 `complete=false` 不变。
- 不登录、不读 Cookie/令牌/浏览器 profile、不绕验证码、不轮换身份、不做付费调用。

修复后脚本 SHA-256：`31748b3c32d78f7569e787abfef87168d7f45edcaf3d50484243dca54356330c`。回归测试 `tests/test_media_discovery_txt_16228.py` 直接调用 `discover()`，防止文本回执再次在解析阶段崩溃。

## 用法

```text
python scripts/research_media_discovery_enforce.py --receipts-dir <receipt-dir> --output-dir <out> --proxy http://127.0.0.1:7890 --max-files 5 --max-items 6
```
