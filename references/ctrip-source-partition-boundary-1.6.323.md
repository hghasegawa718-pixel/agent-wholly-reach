# 携程评论：sourceType 分区与剩余边界（1.6.323）

适用范围：`resourceId=126481`、`resourceType=11`（武夷山国家公园）的匿名公开点评。所有请求无登录、无 Cookie 值、无令牌、无浏览器 profile、无验证码绕过、无身份轮换。

## 本轮新增实测

1. 公共 SSR 页面 `you.ctrip.com/sight/wuyishan22/126481.html` 的 `poiCommentInfo` 给出真实热标签：`-11` 好评 6334、`-22` 消费后评价 5606、`-12` 差评 217；页面显示 `commentCount=13491`。真正的 `poiId` 是 10542436。
2. `getCommentCollapseList` 的 `sourceType` 是有效公开分区。除 `sourceType=1/0` 外，`sourceType>=2` 的 `totalCount` 是 6862；`sourceType=5` 是消费后评价通道，页面级计数 5606，且能返回原分区之外的节点。
3. 以 `sourceType=5` 为主，配合 `starType=0..5`、`collapseType=0/1/2`、`sortType=1/2/6` 分页并union，Unique 从 5957 提升到 **6288**。新增主要来自 `sourceType=5, starType=5, collapseType=1`（窗口提示 3770，仍被截到 3050）以及 `sourceType=2, starType=5, collapseType=1`。
4. 对最大缺口窗口继续细分 `commentTagId=-11/-22/-21/-24/-12`、`pageType=0/1`、`channelType=2/7`、`resourceType=3/11`，没有新增节点。
5. 页面自己的 H5 评论页还调用 `getMyCommentListV2`（`soa2/13444`，公开字段 `resourceId/resourceType/sortType/videoImageSize`）。浏览器内被动观察确认该调用；手动或脚本重放均返回 `430 whaleguard block`，因此只记录接口级边界，不能据此声称覆盖。
6. 每窗返回的 `totalCount + totalHideCount = 13699` 在所有星级分区上恒定，说明 `totalCount` 是当前筛选的可见计数，不是全站点评总量；它不能替代已取得节点数。

## 覆盖结论

- 已取得唯一评论：**6288**（原始回执 `ctrip-source-partition-union.json`）
- 未分区公开窗口提示：**6831**
- 差值：**543**，没有匿名接口可以补齐
- `complete=false`，`complete_basis` 仍是“唯一评论数等于未分区公开 totalCount 提示”

这不能写成全量。`sourceType` 分区只是把匿名可达范围从 5957 推到 6288；剩余窗口在穷尽排序、折叠、星级、标签、页面类型、频道和资源类型后仍被服务端限制在每窗 3050。

## 回执

- `assets/live-receipts-1.6.323/ctrip-source-partitions/manifest.json` 记录全部 SHA-256。
- 主并集 `ctrip-source-partition-union.json` SHA-256 `18eac35a6827d4bd7fcb8660db6cf8b850028b0f6f4db6598b0996d36578691b`。
- 细分边界 `ctrip-fine-partition-boundary.json` SHA-256 `e62661d0db2f9518f9b6a36d3f4a0c02f19b78ecd290506a2ce5e63c367903ba`。

## 后续

携程仍在本轮目标的活动项中。下一轮先等白名单限流恢复，再尝试资源类型 2/12/74 的完整分页与 Trip.com 国际站公开评论页；只有唯一节点数达到未分区公开提示，才把 `complete` 改成 true。
