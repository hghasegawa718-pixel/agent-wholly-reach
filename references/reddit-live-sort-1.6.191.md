# Reddit GQL LIVE 排序支持与边界（1.6.191）

此前 `research_reddit_gql.py` 把 `sortType=LIVE` 当作非法值。实测 Reddit 匿名 GQL 接受 `LIVE`，返回 `PostComments` 数据，因此本版把它加入 `--sort/--sorts` 允许列表与帮助文本；其他五个名称仍按官方接口行为处理。

对测试帖 `1xtzyoo` 用 `--sort LIVE --pages 30` 实跑：30 页读到 2278 个唯一评论，提示 9164，仍有 6 个游标待处理。按 `t1_` 评论 ID 与发版前包内文本资产比对，新增 0，说明 LIVE 是既有六排序窗口的子集。回执 SHA-256 `4bdd0f532c466bca497ec878e84d804cab3ddb165b0aac1f94d7570fa22d0ec8`。

`BEST`、`NEWEST`、`OLDEST`、`RELEVANCE` 四个名称在同一匿名 GQL 上返回 400，不作为可用排序。全程不登录、不读 Cookie/令牌/profile、不绕验证码、不轮换身份；结果 `complete=false`，提示数不等于覆盖。