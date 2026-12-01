# 1.6.276 Facebook 公开回复并集

此前的 Facebook 路线能读公开根评样本，但回复树只覆盖过 5 个主评、6 条回复。本版把已有的 Adlicio 50 条根评回执与两批全新匿名移动页回复窗口合并：第一批 12 个高赞主评、展开 3 轮，得到 8 条回复；第二批 20 个公开主评 ID、展开 1 轮，得到 13 条回复。按公开回复 ID 去重后并集为 **50 根 + 15 回复 = 65 节点**，其中移动页直接确认 20 个目标根评。

新增适配器：`scripts/research_facebook_reply_union.py`。回执：`assets/live-receipts-1.6.276/facebook-reply-union-1123/facebook-reply-union-result.json`，SHA-256 `b95289ee06df3fa61202812e5e6f12409639b08d3f1c7c8828b50af5d252ed16`。它保存 Adlicio 与两份移动回执的 SHA-256，保留 `parent_hint`（来自公开 permalink 查询）和作者、正文、时间提示。

这比旧的 5/6 样本明显扩大，但仍不是完整线程：平台提示远高于已读条数，隐藏、登录可见和被「最相关评论」筛掉的回复不在匿名窗口内。结果保持 `complete=false`；不登录、不读取 Cookie/令牌/profile、不绕验证码、不轮换身份。
