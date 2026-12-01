# 1.6.268 知乎问题评论的公开 SSR 热评入口

此前问题评论适配器只请求 `comment_v5` 与旧版 API，本机匿名请求一律 403 `need_login`，因此记为不可读。本轮发现：部分公开问题页虽然 HTTP 状态为 403，服务器仍把正文和问题/回答下的热门评论嵌在 `#js-initialData` 的 `hotComment` 数组里；匿名浏览器无需调用评论接口就能读到评论正文、作者、赞数和子评数。

## 公开依据

- 知乎问题页自身的 `<script id="js-initialData" type="text/json">` 是站点公开渲染数据；本轮从该节点解析 `initialState.entities.answers.*.hotComment`，不读取评论 API 的 403 正文。
- 页面 DOM 仍显示 `64 条评论`；这个数字只作为覆盖线索，嵌入的热评只有 2 条，不能据此声称全量。

## 新增适配器

`scripts/research_zhihu_question_hot_comments.py --url <公开问题URL> --output-dir <目录> [--timeout 180]`。Python 包装器从插件包内的 `assets/agent-reach/runtime-tools/playwright-node-modules.zip` 临时展开 Playwright，在全新匿名 Edge 上下文运行同目录的 `.mjs` 调用器；结束后临时目录清理。

调用器只持久化：页面 URL、HTTP 状态、`initialData` 的 SHA-256 与字节数、评论标签数字、去重后的公开评论字段（id、正文、作者公开名/token、赞数、子评数、创建时间、资源类型、对象 ID、公开链接、标签、嵌入路径）。403 响应里的 `redirect`/`session` 值不落盘。没有登录、Cookie、令牌、浏览器 profile、验证码求解、身份轮换或自动重试。

## 线上回执

- URL：`https://www.zhihu.com/question/2014397594542040051`
- 页面 HTTP 403，但 `initialData` 89,599 字节，SHA-256 `96130c40fbd57935aca4e57239b7498bc521109609a20c79c6d5114f43f64a0c`
- 页面评论标签：64；实际读到 2 条唯一热评（赞 985 / 189，子评线索 141 / 7）
- 回执：`assets/live-receipts-1.6.268/zhihu-question-hot-comments/result.json`，SHA-256 `4cceb7ff3f57199f52627415caf7748e7baf8784450bc72be33aee8068937d73`
- 从同一页面上下文直接请求三条评论 API 仍全部 403 `need_login`，不把它伪装成成功
- 第二题复核：`https://www.zhihu.com/question/2076417959917111070`，HTTP 403，评论标签 63，实读 1 条热评（赞 495、子评线索 8）；回执 `assets/live-receipts-1.6.268/zhihu-question-hot-comments-2/result.json`，SHA-256 `0c1e9f5134cdebea8633d2e7cd9c03786a200da9004487afcf65af437911c5c5`。两题都证明 SSR 热评可读，也都保留 `complete=false`。

## 边界

- 只覆盖页面嵌入的热评，问题级“64 条评论”与每条评论的子回复树仍未全量读取，`complete=false`。
- 其他问题可能返回不带 `hotComment` 的降级页；读作 0 条时保留状态与哈希，不外推为该问题没有评论。
- 圈子、盐选以及需要登录的完整问题评论树仍未突破；本轮没有读取登录态或绕验证。
