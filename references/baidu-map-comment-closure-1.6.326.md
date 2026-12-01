# 百度地图 POI 评论匿名闭合（1.6.326）

适用公开 POI `uid=6b3f478ebf5dd0723310af64` 的百度地图 choicepage 评论。没有读取 Cookie 值、令牌、浏览器 profile，没有绕验证码、轮换身份或付费调用。

## 实测结果

- 30 个匿名 `comment_sort` 窗口全部 HTTP 200、无错误；按评论 ID 合并后得到 **28 条唯一评论**，与公开 `totalNum=28` 提示完全一致。
- 适配器在提示数闭合且所有原始回执干净时输出 `complete=true`，并记录 `complete_basis`。
- 原始 JSON 与 SHA-256 全部保存在 `assets/live-receipts-1.6.326/baidu-map-closure/`。

## 范围

`complete=true` 只表示该 POI 的匿名公开评论语料达到站点公开提示；隐藏评论、回复树和需要登录的内容仍不在范围内。百度地图只是高德地图的同类替代来源，不能据此声称高德原始 POI 评论已经可读；高德的匿名入口仍保持接口级边界。

## 回执

- `assets/live-receipts-1.6.326/baidu-map-closure/closure.json` SHA-256 `6821ae7e2043d38a7fcc4ad699fda4537f190a5f9845297df7337d00e80e0dc7`
