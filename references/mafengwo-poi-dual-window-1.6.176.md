# 马蜂窝 POI 双窗口匿名扩窗（1.6.176）

上一版只用了 `type=0`，在固定 5 页窗口读到 75 条主评，当时 `type=1` 请求失败。本轮在同一固定代理 `http://127.0.0.1:7890` 下重测，`type=1` 稳定返回另一个**互不相交**的公开窗口：`controller_data.comment_count=77`，5 页 × 15 条，与 `type=0` 的 75 条没有 ID 重合；`type=2..12` 均没有新增唯一点评。

实测命令：

```
python scripts/research_mafengwo_poi_comments.py --poi-id 3474 --types 0,1 --pages 6 --pace 0.15 --proxy http://127.0.0.1:7890 --output-dir <目录>
```

结果：33 次有效请求、**150 条唯一主评、98 条内嵌回复**，`type=0` 与 `type=1` 各贡献 75 条新节点，`hinted_total=11978`、`complete=false`。原始每页响应、筛选字段和 SHA-256 保存在 `assets/live-receipts-1.6.176/mafengwo-dual-window-1190/`；`type0_page1/type1_page1/type0_page5/type1_page5` 的完整 JSON 响应哈希分别为 `3cb851df61ad…`、`5a36bb44fbd4…`、`ad7e6ad1816d…`、`3aaea5d9cd4b…`（manifest 中为完整值）。

深页复核：`type=0/1` 的 `page=6/10/20/50/100` 都回落到第 5 页的同一响应哈希；按网上旧技术文章给出的公开 `_ts`/`_sn` 签名重放 `page=6/10/20/50`，HTTP 200 但仍返回相同页面，没有打开更深的匿名窗口。因此双窗口是该接口当前可证实的上限，不能把 11978 的提示数当作覆盖数。

直接网页路径 `https://www.mafengwo.cn/poi/3474.html` 在本轮只返回 209 字节反自动化探测外壳（SHA-256 `cb7851e716fe40aab682229a1b10530262264f2f958ef12d13a662ca2d198aa7`），没有分类 tab 属性；不尝试解该挑战。Reddit 同时复核：`www.reddit.com/.../.json` 与 `/svc/shreddit/comments/r/<sub>/<id>` 均返回 189908 字节网络安全拦截页（SHA-256 `13bcba13bd1bad5aace04e8a76880b710337a8d595224967e874401832cc203c`），`/svc/shreddit/t3_<id>/comments` 返回 HTML「Page not found」；不把 Shreddit 当作新可用路线。

全程未登录、未读取 Cookie/令牌/浏览器 profile，未绕验证码、未轮换身份或出口；有界样本保持 `complete=false`。
