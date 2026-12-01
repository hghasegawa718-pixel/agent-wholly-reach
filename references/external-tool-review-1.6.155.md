# 外部工具复核（1.6.155）

本轮联网找到并实测三个候选，均不替代已封装路线；这里只记录接口级事实与源摘要，不把搜索结果当成功。

- **bsho5/fbgql**（MIT，源码 ZIP SHA-256 `12fe447ce4d4c374208bae008d35597e2f96d0c2645b33b680acee295a9363f8`）：宣称匿名 Facebook GraphQL 可读公开评论和一层回复。匿名 `doctor` 输出 `doc_id:timeline posts_found=0 (possible doc_id drift)`；对公开 NASA 帖子 `--post-url` 读到 `comment_count=0`、0 条评论。doc id 刷新工具要求真实浏览器会话，不满足当前约束，未打包。
- **bud1mu/tt-dumper**（仓库无 LICENSE 文件）：脚本用 `www.tiktok.com/api/comment/list/` 配 `aid=1988` 和数值游标。按其参数手工实测，接入本包独立路线后得到 2419/2750，与 TikWM 镜像一致，未新增覆盖，因许可不明确不打包第三方源码；路线本身以自有实现封装。
- **`@chilfish/weibo-sdk` 0.8.0 访客 `flow=1`**：随包 MIT SDK 的另一排序可连续翻到 557 页、10992 根评后空批；与已留存的 11013 根评集合只多 4 条、少 25 条。说明这是同一匿名窗口的另一入口，不能回算为全量，也未单独发版。

以上复核保留在 `work/social-v130/evidence-1157/` 与 `work/social-v130/evidence-1155/`，原始响应不进入插件包。
