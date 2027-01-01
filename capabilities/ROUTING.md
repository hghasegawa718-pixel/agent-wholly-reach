# 从自然语言到可验收步骤

从技能根运行。`route` 是离线规则解析器，不是执行器。平台、对象和需求必须再经本仓合同筛选。CLI 返回 0 表示已有候选或观察字段齐备，2 表示有缺口、歧义、合同异常或参数错误。先看 JSON 的 `errors` / `error`、`clarify`、`routes`；失败不能当作“没有结果”。

## 一、分流与对象确认

- 用户只要链接、内容、评论、字幕或现有材料分析，交 AWR。需要调查、事实核查、尽调或研究报告，交 DRL。`handoff` 是提示，不会开案，也不能跳过模式确认、审稿或发布。
- 自然语言短句适合一个对象，或同一查询跨平台发现。逐个核对用户要的动作和明确排除的动作。多个链接、多个账号、各平台动作不同时分开调用；同一对象的多个需要尽量保留在同一计划。长上下文先整理出“对象｜必须做｜不要做｜已有事实｜未满足项”。
- 网址只用于识别主机和对象提示，不代表已验证可达。缺输入时按规范类型补齐；不要将公开链接擅自变成 `local-media`、`corpus`、`root-receipt`。`url`、`public-url` 和 `source-url` 不可随意互换。人名和商品名有歧义时引用原查询，用 `--platform` 指定平台。
- `list` 提供 `aliases`、`intent_terms`、`recipes`、`needs`。能力随本仓变化，表中没有候选的范围只识别名称；不能将 `manual` 或 `review` 提升为自动候选。原生命令和规划器平台名可能不同，例如 `xiaohongshu` 在规划器里归一为 `xhs`。

## 二、组合工作流

表中箭头表示验收后再规划，分号表示独立需求；任务只要求部分动作时不要扩展。需要多个对象时每个对象单独维护回执链。

| 任务 | 拆解和检查 |
|---|---|
| 跨平台发现 | `search` 或平台的 `discovery` → 核域名、路径与稳定 ID → 选定对象后 `body` / `read`。索引只作候选，已知链接直接读对象 |
| 账号历史 | `profile` 与 `timeline` / `posts` / `member-topics` 分开；核作者、时间窗、置顶。V2EX 资料用 `--user`，发帖用 `--username` |
| 正文与评论树 | `body`；`roots` → `replies`。保留父 ID 和每层计数。小红书一个窗口可能已有回复，先验证已有行，不再重复抓取 |
| 视频完整内容 | 元数据；`subtitle`；`video` 展开 `frames` 和 `audio`。已有本地视频才声明 `local-media`。核同一对象与时间码；视频、字幕、评论是不同产物 |
| B 站弹幕 | URL → `metadata`，检查是否真的取得 CID → `danmaku`；分段需求用 `segmented`，先取得元信息和分段再合并。弹幕情绪不等同评论情绪 |
| 多来源舆情 | 每站单独取根评与回复 → 校验语料 → `merge`（至少两份不同输入）→ `sample`。说明分母、去重规则与截断，不从热门评论推断总体 |
| 论文与引用 | `paper` 展开 `bibliography`、`fulltext`、`corrections`。书目、原文、DOI 各有输入要求，缺条目不能把搜索摘要算论文全文 |
| 企业尽调 | `filing`；独立材料交叉核对；`table` → `numeric`。页码、单位、期间和公式都须可复查。没有独立来源能力就保留缺口 |
| 商品与口碑 | `discovery` → 确认商品或商铺对象 → 读取可用详情和评论。商品价格与证券 `quote` 不混用，商户 ID 与 POI ID 分开 |
| 历史溯源 | `history` 展开 `archive` 与 `body`。分辨历史快照、当前页、作者和发布时间；同一内容的转载不计独立来源 |
| 多语种核对 | `breadth` → 原文定位与实体对齐 → 复核时间、数值和反例；不要把翻译或同名当身份依据 |
| 研究交付 | DRL 按当前工作台 `workflow` 取件、写稿、核验、独立审稿与发布。AWR 的返回、历史审计与格式检查均不能代替发布 |

## 三、失败与重新规划

```powershell
python -B capabilities/plan.py route --text '公众号文章搜索' --have query
python -B capabilities/plan.py route --text '公众号文章搜索' --have query --failed discovery=scripts/adapters/wechat/research_sogou_wechat.py
python -B capabilities/plan.py route --text 'YouTube 视频评论和楼中楼' --have url root-receipt --records
```

- 第 2 行仅演示无权限边界的普通失败。每个 `--failed` 必须是本对象、该需求的已尝试候选；重复传入所有既有失败项，保留本轮 `--have` 和停止事实。不自动访问任何站点。候选耗尽后报告 `alternatives_exhausted`，不能无限重试。
- 第 3 行从 stdin 读 JSON 数组。先从真实回执规范化到[字段合同](README.md)，一项需求一行，不手编成功。至少含 `need,kind,state,script,method,object_id,source,scope,receipt,locator,target_match`；计数类还需 `count,complete`，回复需 `parent_linked`，下游需 `input_receipts`。先完成根评，确有根评回执后才传 `root-receipt`。`check` 只验证声明字段，原文件和对象需另核。
- `routes[].check` 的 `gaps` 列缺失，`blocked_by` 列未满足上游，`review_records` 需要人工检查，`partial` 保留窗口限制。已有失败记录先审原因，重新提交仅已核实的观察与明确的失败排除项，不得删掉边界。检索结果与详情是不同对象时另起对象计划，不把候选结果集 ID 当作帖子 ID。
- 真正要求站内时用“只查站内”并检查 `source=direct`，只对登记有 `direct_needs` 的动作放行。原生未证实时显示 `direct_not_verified`。普通发现可用公开索引兜底；`union` 是并集，不能保证只在失败后访问索引。边界规则优先于兜底。

## 四、本仓平台名称和需求索引

`list.host` 列出系统、架构和 yt-dlp 来源。检测到本仓已校验文件、虚拟环境、Termux 命令、PATH 或隔离 Python 模块时，YouTube 搜索只需 `--have query`。否则等待依赖；手填 `--have yt-dlp` 无效。受限设备须在可信主机重新规划，不能靠补填 `trusted-host` 解锁。

以下为本次登记快照。仅列平台专属候选的需求，非实时可用性声明；其他通用需求由 `*` 卡按输入筛选。

| 规范名 | 其他写法或域名 | 平台候选需求 |
|---|---|---|
| `amap` | 高德、高德地图、gaode、amap_review、amap.com | 仅识别，暂无专属候选 |
| `baidu` | 百度、百度地图、baidu_map、baidumap、baidu_lbs、map.baidu.com | places, roots |
| `bilibili` | b站、哔哩哔哩、bili、bilibili_video、bilibili.com、b23.tv、b 站 | bas-package, body, captions, danmaku, discovery, dm-corpus, dm-merge, dm-meta, dm-segments, hot, media-index, metadata, read, replies, roots, search, subtitle |
| `bluesky` | 蓝天、蓝sky、bsky、bsky.app | public-post |
| `boss` | boss直聘、直聘、zhipin、zhipin.com、boss 直聘 | body, discovery, job, read, search |
| `ctrip` | 携程、携程旅行、ctrip.com | answers, body, roots |
| `dianping` | 大众点评、点评、dianping.com | discovery, ranking, ranking-pages, shop |
| `douban` | 豆瓣、豆瓣小组、douban_group、douban_topic、douban.com | body, replies |
| `douyin` | 抖音、douyin_video、aweme、douyin.com | discovery |
| `facebook` | 脸书、fb、facebook.com | body, discovery, profile, read, search |
| `fliggy` | 飞猪、fliggy.com | 仅识别，暂无专属候选 |
| `generic` | 通用、通用网页 | batch, body, discovery, feed, metadata, render, static-site |
| `github` | gh、github_repo、github.com | body, discovery, read, repository, search |
| `instagram` | 照片墙、ig、ins、instagram.com | discovery, merge, metadata, posts, profile, search |
| `jd` | 京东、jingdong、jd.com | discovery |
| `kuaishou` | 快手、ks、kuaishou.com | merge |
| `linkedin` | 领英、linkedin.com | body, discovery, job, jobs, read, search |
| `mafengwo` | 马蜂窝、mafengwo.cn | roots |
| `misc` | 其他平台、杂项 | 仅识别，暂无专属候选 |
| `qq` | qq频道、qq视频号、qq_channel、pd.qq.com | channel-list |
| `reddit` | 红迪、reddit.com、redd.it | archive, archived-body, body, discovery, merge, read, roots, search, subreddit, topics |
| `smzdm` | 什么值得买、值得买、zhidemai、smzdm.com | body, discovery, roots |
| `sohu` | 搜狐、sohu.com | 仅识别，暂无专属候选 |
| `tiktok` | 抖音国际版、国际版抖音、douyin_intl、tiktok.com | 仅识别，暂无专属候选 |
| `tumblr` | 汤不热、tumblr.com | body, discovery, feed, merge, metadata, replies, roots |
| `v2ex` | v站、v2ex.com | body, hot, member-topics, node, profile, read, replies, topics, user |
| `web` | 网页、网站 | body, discovery, read, search |
| `wechat` | 微信、公众号、微信公众号、微信视频号、weixin、gzh、mp_wechat、mp.weixin.qq.com | body, discovery, metadata, quoted-excerpts |
| `weibo` | 微博、新浪微博、weibo_com、sina_weibo、weibo.com、weibo.cn | discovery, merge, ranking, roots |
| `x` | 推特、twitter、tweet、x_com、twitter.com、x.com | discovery, feed-merge, list, profile, replies, roots, search, timeline, tweets |
| `xhs` | 小红书、小紅書、红薯、xiaohongshu、rednote、xhs_note、xiaohongshu.com、xhslink.com、小红薯 | body, comments, discovery, read, replies, roots, search |
| `xianyu` | 闲鱼、goofish、goofish.com | 仅识别，暂无专属候选 |
| `xueqiu` | 雪球、xueqiu.com | discovery, quote, search |
| `youtube` | 油管、yt、youtu、youtube.com、youtu.be | captions, discovery, metadata, read, replies, roots, search, subtitle |
| `zhihu` | 知乎、zhihu_question、zhihu_answer、zhihu.com | comment-pages, discovery, roots |

未登记为本规划器平台的名称（如贴吧、淘宝、维基百科、小宇宙、Hacker News）不自动改投其他平台。

## 五、动作词表

按最长词组匹配，再按对象区分。例如“发帖记录”在 V2EX 是 `member-topics`，Instagram 是 `posts`，X 是 `timeline`。词表不授予不存在的能力。

| 需求或组合 | 常见表达 |
|---|---|
| `answers` | 问答 答案列表 |
| `archive` | 历史快照 网页存档 存档 archive |
| `archived-body` | 归档正文 |
| `audio` | 音轨 音频 声音 audio |
| `bas-package` | 高级弹幕包 |
| `batch` | 批量读取 |
| `bibliography` | 文献检索 搜论文 论文检索 参考文献 |
| `body` | 读原文 原文 读正文 正文 全文内容 文章内容 帖子内容 详情 读取内容 body |
| `breadth` | 多语种检索 多语种搜索 |
| `captions` | 字幕时间码 |
| `channel-list` | 频道列表 |
| `comment-pages` | 评论翻页 |
| `comments` | 笔记评论 笔记的评论 |
| `compare` | 比对原件 |
| `comparison` | 语料对比 |
| `convert` | 转换文档 |
| `corrections` | 勘误 撤稿 |
| `coverage` | 社区覆盖 |
| `danmaku` | 弹幕 弹屏 danmaku |
| `discovery` | 发现候选 找链接 |
| `disposition` | 处置清单 |
| `dm-corpus` | 弹幕语料 |
| `dm-merge` | 合并弹幕 |
| `dm-meta` | 弹幕元数据 |
| `dm-segments` | 弹幕分段 |
| `draft-input` | 写作材料包 |
| `extract` | 提取正文 |
| `feed` | 订阅源 rss |
| `feed-merge` | 合并订阅源 |
| `filing` | 财报 公司公告 |
| `frames` | 画面 抽帧 视频帧 逐帧 frames |
| `fulltext` | 全文 文献全文 |
| `gain` | 信息增益 |
| `graph` | 证据图谱 |
| `grounding` | 引文核验 |
| `hot` | 热门 热门列表 hot |
| `hypotheses` | 竞争假说 |
| `job` | 职位详情 岗位详情 |
| `jobs` | 职位 岗位 招聘 工作机会 jobs |
| `list` | 推文列表 |
| `markdown` | 转为markdown 转markdown |
| `media-coverage` | 媒体覆盖 |
| `media-index` | 媒体索引 |
| `member-topics` | 会员发帖 |
| `merge` | 合并评论 合并回执 |
| `metadata` | 元数据 基本信息 metadata |
| `node` | 节点主题 节点列表 |
| `numeric` | 复算 数值核算 |
| `paper` | 论文综述 文献综述 |
| `places` | 地点搜索 搜地点 |
| `posts` | 账号帖子 |
| `profile` | 个人资料 用户资料 账号资料 个人主页 账号主页 博主资料 账号是谁 他是谁 账户资料 用户信息 资料 profile |
| `public-post` | 公开帖子 |
| `quote` | 行情 股价 报价 股票价格 实时价格 quote |
| `quoted-excerpts` | 文章摘录 |
| `ranking` | 热搜 排行榜 榜单 ranking |
| `ranking-pages` | 榜单翻页 |
| `read` | 读取 读一下 看一下 看看 read |
| `receipt-index` | 回执索引 |
| `render` | 页面渲染 渲染网页 |
| `replies` | 楼中楼 二级回复 子级评论 二级评论 回复 replies reply |
| `repository` | 仓库信息 代码仓库 repository |
| `resume` | 恢复包 |
| `roots` | 一级评论 根评论 主评论 评论区 评论 留言 热评 底下的人怎么说 大家怎么说 comments comment |
| `sample` | 评论情绪分析 评论情绪 评论分析 口碑分析 情绪分析 情感分析 舆情分析 情绪分布 舆情 观点分布 sentiment |
| `search` | 搜索 检索 搜一下 搜寻 查找 只搜站内 找一下 搜搜 搜 找 search find |
| `segmented` | 分段弹幕 |
| `shop` | 店铺详情 商户详情 |
| `source-history` | 来源历史 |
| `static-site` | 站内遍历 静态遍历 |
| `structured` | 结构化提取 |
| `subreddit` | 子版块 子版 帖子列表 |
| `subtitle` | 字幕 字幕轨 逐字稿 subtitles subtitle captions |
| `table` | 表格 提取表格 |
| `thread` | 完整评论树 评论和回复 评论及回复 |
| `timeline` | 发帖记录 发帖列表 发过什么 发了什么 在发什么 创作变化 历史投稿 投稿记录 时间线 最近动态 最新推文 用户动态 用户帖子 历史帖子 历史发帖 近期发文 最近发了什么 时间轴 timeline tweets |
| `topics` | 主题列表 |
| `tweets` | 推文时间线 |
| `user` | 会员资料 |
| `video` | 视频讲了什么 视频的内容 视频内容 完整看视频 视听分析 视频讲什么 看完视频 |
