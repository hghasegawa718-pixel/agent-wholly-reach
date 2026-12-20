# 互联网侦探：失传媒体与物证溯源手册（Internet Detective Playbook）

> 蒸馏自 B 站 UP 主「黑八即幽默」合集《互联网大冒险》（season_id `9407391`，全 7 期，2026-10-25 ～ 2026-12-11）的完整调查流程。
> 每一条方法都至少在两期里被实际使用并改变过结论；案例时间戳见研读报告。专名以原视频为准（部分 ASR 听写可能不准）。
> 适用：老广告曲/罐头音乐、表情包母本、古早小游戏隐藏内容、禁曲都市传说、早期截图/照片、老论坛帖的"最早出处、原始母本、作者/地点"考据。

---

## 一、总纲：侦探循环

```
R0 立项      把谜题写成 3–6 个可检验问题；列出时间锚点（最早出现、载体发布日、不可能晚于/早于的日期）
R1 现场固定  拿到当前最好/最原始的样本；哈希+元数据+快照；不改原件
R2 假说树    至少 3 个互斥假说；每个写"若为真应看到什么、若为假会被什么杀死"
R3 找母本    沿载体向上游找未被二次处理的版本；用尺寸/采样率/体积/哈希预测并检索
R4 六路取证  物证 / 档案 / 谱系 / 现实世界 / 人 / 否定证据（并行展开）
R5 交叉验证  ≥2 条独立证据同向才升为高置信；反例要么解释、要么改假说
R6 结案      已确认 / 高置信 / 仍未知 / 已排除 / 数据已灭失；失败也是结论，公开悬赏下一步
R7 纠错      收到新证据该改就改、该换源就换源；承认绕了远路
```

**一句话公式**：把"口碑"降级为假说，把"平台标签"降级为线索；用物证锚定时间与载体，用档案补全谱系，用现实资料独立验证；最后明确结案。

---

## 二、先看题型选起手式

| 谜题长相 | 第一动作 | 本期例 |
|---|---|---|
| 音频/配乐出处不明 | 核实已有署名→找未二压版→编码器/采样率/声道→音色与乐理统计 | SCARSONG；诡异广告小曲 |
| 网图/表情包出处不明 | 最早可信帖→同图 MD5→最高清母本→EXIF/色深/压缩伪影 | 三男生惊讶脸；木屋女鬼 |
| "隐藏内容/不存在的怪物" | 拿官方原包→资产清单+数据表+代码逻辑→像素/字节级验证 | 4399《3D鬼打墙》 |
| 都市传说/禁曲 | 找最早文本→错别字/机翻/拼凑→数据库证空→原作者辟谣→传播学 | 三大禁曲 |
| "谁最早/谁开创" | 先定义维度→每个候选钉时间锚点→原帖原图→再创作与版权改编 | 熊猫头 |

---

## 三、工具：`detective` 子命令（两个 skill 通用）

DRL（scripts 唯一源）：

```bash
python scripts/drl.py detective version
python scripts/drl.py detective inspect SAMPLE                     # 可多个文件
python scripts/drl.py detective compare MASTER CANDIDATE           # --out cmp.json 可存盘
python scripts/drl.py detective wayback "https://example.org/old/" --prefix --from 2000 --to 2012 --limit 500 --out wb.json
python scripts/drl.py detective add --evidence case/evidence.jsonl --kind archive --confidence high \
  --claim "旧站快照包含原始 21MB WAV 下载链接" --source "https://web.archive.org/..." --method "detective wayback" --notes "下一步查文件指纹"
python scripts/drl.py detective report --evidence case/evidence.jsonl --out case/report.md --title "某某案"
```

AWR：`python awr.py run detective <同上子命令>`（Windows 用 `.\awr.ps1 run detective ...` 或 `.\drl.ps1 detective ...`）。

### 3.1 `inspect`：物证初检（每件证据第一步）

返回 `artifact`：`hashes{md5,sha1,sha256,size}`、`magic{format,mime}`、`mtime_utc`、`image{format,width,height,mode,frames,animated,info,frame_durations_ms,text_fields,dominant_palette}`、`media{format_name,tags,streams}`（ffprobe）、`zip{entries,sample}`、`signals{urls,software_tags,file_like}`、`warnings`。

判读：
- `signals.software_tags` 里出现 `Lavf58.76.100`、`LAME`、`Adobe Photoshop`、`ImageMagick` 等是编码/后期工具线索；**编码器版本只证明"由该版本工具写出"，不直接等于创作时间**，要写成"大概率/时间窗"。
- `mtime` 是最后一次写入/复制时间，不是创作时间；光盘镜像内文件时间、EXIF、PS 保存时间才有证物价值。
- GIF `frames>1` 看 `frame_durations_ms.unique`（帧时长组合也是指纹）；256 色抖动残差是"是否曾为 GIF"的检验点。
- 图片 `dominant_palette` 可做"重上色/翻新/压缩"的粗比对；精确比对用 `compare`。

### 3.2 `compare`：母本 vs 候选（同一张图的不同版本？）

返回 `byte_identical`、`dhash_distance`、`ahash_distance`、`histogram_intersection`（0–1）、`mean_abs_diff_32x32`、`verdict`。
- `identical`：字节完全相同。
- `near_duplicate`：dHash≤4 或 aHash≤4，或 32×32 均差≤6（压缩/缩放版通常落这里）。
- `related_candidate`：dHash≤12 或均差≤14 或"直方图交集≥0.8 且 aHash≤14"。
- `different`：都不是。
- 注意：感知哈希是线索不是作者证据；**翻转/镜像/裁切/旋转会显著改变哈希**，必要时先手工裁到同一区域再做。**屋顶翻新、脸部 P 图等会让整图反搜失效**，改搜不变的结构特征。

### 3.3 `wayback`：档案考古（Internet Archive CDX）

- 精确 URL：首次/末次抓取、状态码/MIME 统计、按 `digest` 聚合的"内容版本簇"（同一 digest=同内容，digest 变了=内容变过）。
- `--prefix`：枚举该前缀下所有被存档过的 URL（找旧站目录里的原始素材、被删页面、`*.wav`/`*.mid` 下载链接）。
- 用于：原帖/原站/旧官网/旧素材分类页；注意抓取时刻与站内编号（如编号 43927–43942 连续 16 个文件，说明管理员一次导入一批）。
- 站会关停（如 Egloos 2023-06-16 清空，仅存前一日快照）——看到"平台即将关停/已关停"先找最后快照。

### 3.4 `add` / `report`：案卷与交付

证据卡字段：`id`（自动 E001…）、`kind`（artifact/archive/search/interview/negative/hypothesis/gap/observation）、`claim`（可证伪断言）、`source`、`observed_at`、`method`、`confidence`、`supports`/`refutes`（假说编号）、`quote`、`notes`。
`report` 输出：证据统计 → 已确认/高置信 → 线索/待证 → 反证与负面 → 其他 → 时间线 → 未解问题与下一步。

置信刻度：`confirmed` 一手实物/原文直接证明；`high` ≥2 独立可靠来源一致；`medium` 单一可靠来源或强间接；`low` 线索待核；`refuted` 已证伪；`negative` 查过未命中。

---

## 四、六路取证：具体打法

### 4.1 物证（文件字节不会说谎，但会老）

- 哈希三件套：MD5 用于老平台/老客户端寻址（QQ 表情以 MD5 落盘、网盘秒传、图床指纹）；SHA-256 用于样本一致性。跨平台同图"编号不同但 MD5 相同"→同一份字节被多次转发。
- 魔数 > 扩展名；文件头部字符串里常有编码器/软件/路径/URL。
- 老光盘/老软件：8.3 文件名限制（主名最多 8 字符）。目录里所有文件被统一截断是"来自同一张旧光盘"的强旁证；把截断名还原成真名（`ScarSong` ← `Scary Song`）能成为检索钥匙。
- 尺寸算术：44.1kHz/16bit/立体声 21,124KB → 22,050Hz/单声道 ≈ 1/4 = 5,281KB；用"时长+体积+文件名"去复古光盘/转储库检索。
- 解包：先资产清单（数量、编号范围、命名语言/缩写），再数据表（描述空填、编号 0/21），再源码（公式、数组长度、越界）；"为什么留着"要能落到一行代码逻辑。
- 图片：母本是 640×480 而不是 530×377；体积异常大说明 EXIF/缩略图/文件头还在；GIF 单帧 ≤256 色→抖动棋盘格，真彩近 4 万色可排除 GIF 抽帧；提亮暗部+逐像素差（最大差 0）能发现占位底图；逐行色温曲线可读交流电频率（50Hz 余辉偏暖黄）；早期 USB 摄像头有蓝色插值伪影。
- 音频：先确认不是二手转码（采样率、左右声道相关性、假立体声）；编码器标签时间窗（如 `LAVF55.10.100` 只活在 2013-06-24~25）；乐理统计（BPM、音符数、黑键数、和声进行、未解决音）；音色库/音源版本差异可解释局部不协调；做重制版反向验证。

### 4.2 档案（旧页面比搜索引擎记得久）

- 渠道：Wayback/CDX（含前缀枚举与 digest 聚类）、平台公开 API（发布/编辑/上传时间、章节、评论）、旧版页面/旧官网废页、行业旧报库、老论坛评论区（如首发游戏站 2013 年 7 月评论）、Internet Archive 的老软件/老音源/老表情包（EIP）镜像。
- 关键判读：
  - **上传时序**：文字 23:10 发出、图片 12 分钟后才补→配图多半是网搜配图（加上图文季节/天气矛盾即可定论）。
  - **站内编号**：43927–43942 连续 16 个＝同批导入；条目名与他人的命名规律不同→单独立即显眼。
  - **旧站消失是证据**：猫扑关停、Wayback 中 >95% 配图 404、老图床/老社交站清空→说明"找不到"是数据灭失，不是没查。
  - **评论区/旧帖是混合体**：既可能给出一手补充（亲历者、管理员、原作者），也可能重复错误答案；逐条回到物证。

### 4.3 谱系（相似不等于同源）

- 对相似音乐做量化比较：拍号、每节音数、重音排列、调式/降号、是否逐音一致；把"所有变奏/翻奏/采样版"听完再下结论。
- 结论常常是"共同祖宗"而不是"直接改编"（1977《Castle Walls》/1973《驱魔人》/1978《月光光心慌慌》→共同影响；广告小曲没有一首逐音相同→转向纯音效假说）。
- 对网络梗分清："原始画面年份 / 上传到网上的时间 / 被做成表情包的时间 / 被 P 进某模板的时间"。
- 注意再创作与规避：剪掉熊猫耳朵做"魔物头"避版权；假图用《太阳》的眼睛与《月亮》的嘴拼接；假"愚者/世界"台词是 2016 年网友二创。
- 传播路径旁证：不同平台图片编号不同但字节相同→经 QQ 表情等原字节通道；某张图带两岸水印→混收图包；图床不压缩→母本长存。

### 4.4 现实世界（把像素锚回物理世界）

- EXIF：设备型号（如 2001 年 Sony 手持 DV，支持记忆棒拍 640×480 静帧）、快门时间精确到秒、后期软件与保存时间（Photoshop 7.20 次日 19:22 最高质量 12）。
- 地理推断链：建筑形制（韩式廊台 툇마루、格扇门、墙纸）→国家；植被（毛竹/孟宗竹越冬线）→最南两道；取暖/烟囱形制（北部高烟囱拔风 vs 南部墙根陶瓮烟道）→南方；朝向（背竹林挡西北风、南面向阳）与拉手影子角度→下午 4 点低角度西南夕阳→与 EXIF 16:01 互证。
- 检索时别只搜整栋：**屋顶翻新会毁掉颜色轮廓**；用"大竹林 + 折角/ㄱ形草屋"去本地博客/新闻图库找游客照；对比左翼厨房、折角、右侧主屋、泥墙宽度。
- 影视/报纸：KBS 1998-07-21《传说故乡·竹鬼》剧集资料；旧官网 1998 拍摄现场照（屋顶蓝头灯、围观村民）；旅行作家页面 published_time 2003-11-23（听写常误作10-23；同屋 45° 照片与报上原话）。
- 通用教训：**先做最基础的检查**。原图直接以图搜图可能就够（后记观众一眼找到）；不要默认"前人搜过没找到＝搜图无效"。

### 4.5 人（一手者的一句话胜过千条转述）

- 作者辟谣帖（《嫁衣》吴虹飞 2009-08："只是一首普通情歌"；《妹妹背着洋娃娃》改词者 2010 说只是恶搞生日贺词；"被诅咒"的陈珂亲自冒泡）。
- 知情人线索：原帖作者上传记录、公园旧官网照片拍摄者、报纸作者、评论区从业者（注意：匿名"业内亲戚"仍是线索，标 low）。
- 认证/认领：广告小曲结尾公开征集当年穿山甲曲库经手人/原作者；表情包保留当事人的认领可能。
- 公开纠错：UP 因观众指正换源；后记感谢用更简单方法找到的观众。可信研究流程要允许被观众/新证据推翻。

### 4.6 否定证据（0 命中也要写清范围）

- 例：旧 QQ/EIP 表情包里 8,851 张 0 命中；全网 16 万首 MIDI/曲库 0 命中；公网文件指纹 0 命中；旧视频站 127 支宿舍自拍无一匹配；遗产名录逐个排查无果。
- 写法：查了什么库/站、检索条件/指纹、命中 0、为什么这一路到此为止、还有哪条路（内部元数据、原作者认领）。
- 证空对"不存在"的曲子尤其有力：全球音乐数据库查无 + 最早文本被证明是笔误/机翻/拼凑 → 可判"虚构"；但"查无"对可能被私有保存的东西只能判"公开渠道未找到"。

---

## 五、九条纪律（防误判）

1. 平台标题/歌手/百科/AI 回答都可能是二手污染（`Flash 8` 是网站不是歌手；`Suspense Opening/何亚东` 是 2019 年改名重传+建词条；"金献坤"是错人名）。
2. 先杀最顺耳的假说：设计能证伪它的检验（时间线矛盾、资产不存在、发行日期晚于出现）。
3. 尽量拿到未二压母本，并用哈希确认样本没被动过（4399 版=海外版哈希一致；电子包浆会骗过音色鉴定）。
4. 区分时间：画面/作品创作时间 ≠ 上传时间 ≠ 编码器时间窗 ≠ 成为梗的时间 ≠ 你找到它的时间。
5. 角色要分清：上传者、搬运站、汇编者、版权方、作者不是同一个人（闪吧/光盘公司/买断作曲者）。
6. 转码/翻译/手滑会制造新"幽灵"：黑色星期五、1959、麦地那、HL、GIF 抖动、屋顶翻新。
7. ≥2 条独立证据同向才升"高置信"；同一来源的转述不算独立。
8. 评论/记忆是线索不是证据；负面与失败入账。
9. 找不到就诚实结案并公开可复现链；有新证据就换源/修正。

---

## 六、案卷交付模板

```markdown
1. 目标与范围（谜题、时间锚点、现有样本与来源）
2. 结论摘要（一句话 + 置信度）
3. 证据统计（confirmed/high/medium/low/refuted/negative 各几条）
4. 已确认与高置信结论（每条：断言/来源/方法/记录时间/原文摘录）
5. 线索与待证
6. 反证、已证伪与负面证据（查了什么没命中）
7. 时间线（记录时间 | 编号 | 类型 | 置信 | 断言）
8. 未解问题与下一步（找谁/查哪个库/悬赏认领）
9. 复现命令与样本哈希
```

用 `detective add` 建卡、`detective report` 出稿；需要多假说竞争时接 DRL 的 `ach`，交付前可跑 `audit` 检查数字/引用漂移。

---

## 七、七案留下的"可迁移招式"速记

1. **SCARSONG**：平台元数据污染 → 听感量化排除改编 → 素材站 Wayback → 8.3 截断名破译 → 采样率/体积算术预测 → DiscMaster 指纹命中 1998 光盘 → 逆向内部表得《Scary Music 3》与买断作者边界。
2. **三男生表情包**：旧帖回捞把最早记录前推；同图 MD5→QQ 表情原字节链；MD5 直查图床；拆 8851 张旧表情 0 命中；256 色抖动排除 GIF；巴哈姆特 320×240 母本；日光灯 50Hz 色温曲线 + USB1.1 伪影定"大陆宿舍 2005–2008"；平台灭绝→无法找回。
3. **三大禁曲**：最早帖文本考古；错别字造歌、机翻穿帮；全球曲库证空；原作者亲自辟谣；诅咒营销从 1936 年《黑色星期天》就有。
4. **3D鬼打墙**：官方原包哈希；45 个网格编号 1–20；楼层上限 17；两黑卡像素差 0→提亮见占位底图；得分×等级→数组下标→删卡崩溃；假图由太阳眼/月亮嘴拼成；源头是 2013-07-11 海外玩家一句评论。
5. **广告小曲**：先排除 AI/编曲 App；识别 44.1kHz 假立体声"电子包浆"→穿山甲 SDK 固定地址拿 48kHz 母带；`LAVF55.10.100` 28 小时版本窗；120BPM/148 音符/0 黑键；400+ 老音源频谱匹配；16 万首扫描 0 命中；诚实"败北"。
6. **熊猫头**：先分维度；VCD 352×240；崔成国真名；2010 广告首播推翻 2009 钢子记忆→金馆长第一；剪耳"魔物头"避版权；熊喵喵 2023 小红书→AI 时代翻红；评论区公开勘误换源。
7. **木屋女鬼**：抢救 Egloos 关停前一日快照；上传时序+文图矛盾判"配图网搜"；640×480 母本 EXIF（Sony 机型/2003-11-04 16:01:47/次日 PS 保存）；建筑/竹越冬线/陶瓮烟囱/朝向影子四重地理推断；名录排查失败→换"竹林+折角草屋"搜本地博客找到潭阳郡公园；旧官网 1998 拍摄照+일요신문 页面 published_time 2003-11-23（听写误10-23）旁证→KBS《传说故乡·竹鬼》布景；后记承认原图直接搜图即可。

### 7.1 延伸实战（2026-12-20，AI Agent）：失传媒体吧帖 11308913038《寻找一首歌曲》→《蓝色》

- **原始求助（待解决）**：`https://tieba.baidu.com/p/11308913038`（AWR get 返回 10 条，root_comment 7 / reply 3）。发帖人记得 2023 年夏天学校合唱团唱过：“考试过后，书包很轻，骑上自行车，午后气温，二十五度……耳机里面，恰好是我最爱的歌”“手上拿的是冰可乐”“可我的蓝色却消失了，消失了，蓝色去了哪里？蓝色去了哪里？”。回复只有猜测“中央少年广播合唱团”等，未定曲名。
- **破案路径**：① 抓住帖内猜测的“中央少年广播合唱团”作检索入口（比拿整段口语歌词硬搜有效）；② 搜索“蓝色 中央少年广播合唱团”找到 **CCTV-14《大手牵小手》2020-03-16 节目页**（标题《蓝色》，演唱：总台央广少年广播合唱团，200/61,609B）与 **南方plus 2019-07-21 第七届中国童声合唱节报道**（中央少年广播合唱团演唱《蓝色》；作曲孙玥与孩子们同台）；③ **B站 BV164411U7aR P9** 标题为《中央少年广播合唱团〈蓝色〉》（385s）与 **优酷 2019-11-30 教学视频**（含原创合唱作品《蓝色》）互证；④ 微信作品表/小红书合唱谱摘要给词作者“咸鱼精”、孙玥曲，并出现“考试已过/书…车…/蓝色”的片段；⑤ 用 yt-dlp 下 B 站 P9 音频（9,329,042B）本地 Whisper 转写：开场作曲者说词作者是编剧、歌词写成三段、像毕业剧；唱段识别出“二十五”“冰可乐”“我最爱的歌”“蓝色的笔记”（合唱识别有噪声，只作辅助）。
- **结论（high）**：所求歌曲为 **《蓝色》**，**中央少年广播合唱团（总台央广少年广播合唱团）**演唱，**作词：咸鱼精；作曲：哎呦-孙老师（孙玥）**；2019-07-20 第七届中国童声合唱节开幕式演出，2020-03-16 CCTV-14《大手牵小手》播出。证据卡 E001–E009 与报告：`bili-detective/cases/tieba-11308913038/evidence.jsonl`、`report.md`。
- **可迁移**：待解决问题的原帖猜测/碎片本身就是检索钥匙；用**机构名+节目/活动名**定位官方节目单/演出视频，比通用搜索引擎硬搜口语歌词可靠；标题/卡司/作曲 credits 的多条独立来源 > 单条疑似谱面；自动转写只作辅助，需人工看关键词与原始节目页。

## 八、平台与资源地图（回看原片画面 + OCR 字幕核对版）

> 2026-12-20 二次核对：下载 7 期 1080p 视频，按 2 秒/帧抽帧（2292 张）并对关键画面做 OCR，逐帧实看了各期的站点界面、终端输出、光盘目录与专家信息。下表**只收画面或原声能确认的平台**；只在口播里被转述、或 ASR 听写不确定的，标注"待核"。
> 可执行查询：`python scripts/drl.py detective sources [--category K] [--query 关键词]`（AWR：`awr.py run detective sources`）。脚本内 `RESOURCE_MAP` 与本节同步，共 39 条。

### 8.1 平台写的 / 人说的：音乐平台、百科、问答、社区

| 平台 / 资源 | 用来做什么（实际画面） | 获取 / 访问方法 | 期 | 坑与备注 |
|---|---|---|---|---|
| **QQ音乐** | 查 `flash8` 歌手页：简介"flash8，代表作《SCARSONG》"、单曲 4、MV 19、关注 2564、热门歌曲列着 SCARSONG/脚步-35；也作为百科词条的参考资料源 | 公开网页/App 直接看歌手页、单曲、专辑、发行信息 | SCARSONG、广告小曲（平台名对照） | 歌手名可以是素材站名；平台元数据由上传者/编辑写入，不等于作者 |
| **网易云音乐** | 对照查同一首曲子的歌手主页（更神秘，连歌手主页都没有）；《嫁衣》等歌曲评论区截图被当传播样本 | 公开网页/App | SCARSONG、三大禁曲 | 没有主页≠没有来源 |
| **百度百科** | 查《Suspense Opening》词条：专辑《敖家梦魇》、歌手 Mark T. Kevin（本名何亚东）、发行 2016-05-12、上线平台 QQ音乐/虾米音乐；代表作用词条里写着《绝地求生》《GTA5》、2007 年发过多首现代曲目的钢琴翻奏；又查所谓香港网剧《敖家梦魇》词条（2019 年、出品公司/主演/成本 2.33 亿港元等） | 公开网页；重点看**参考资料列表**（QQ音乐、时光网 Mtime、1905 电影网）与播报/编辑痕迹 | SCARSONG、三大禁曲（禁曲词条） | 词条可被改名重传者/营销号/AI 批量污染；引用源存在≠内容真实；虚构网剧与串改代表作是识别点 |
| **百度知道** | 找最早帖/求助帖：2007 年"三大禁曲"帖；2012-06-21 有人找黑人表情；2014-04-04"求 3D 鬼打墙世界图片"；2016-04-16 答主 Fireflylalala（394 赞）整理的"愚者/世界"台词 | 公开网页搜索；记录提问/回答日期与答主 | 三大禁曲、熊猫头、3D鬼打墙 | 2007 帖本身是二手转抄；台词/假卡是网友创作；源码页显示 `中文歌词百度知道</title>`，说明《第十三双眼睛》"英文原词"来自百度知道页面的机翻内容 |
| **百度贴吧** | 2011-05-03 贴吧帖（求三人惊讶表情，250×188 原图贴到 46 楼）；暗黑破坏神吧"刚子/毕须博须A（毕老师）"科普文与 2012 怀念帖；魔兽世界吧、李毅吧（金馆长传播）；2007 年高登/ACFUN/猫扑等 | 公开搜索 + 旧帖/归档；UP **自写脚本**拉当天活跃老吧友，半个月恢复 200 多条帖子，按配图尺寸找漏网之鱼（把最早可信记录前推 28.6 小时） | 三男生表情包、熊猫头 | 帖可删可沉，吧友记忆会错；回捞脚本要限速；吧友 ID 与时间戳要截图留档 |
| **豆瓣** | 2008-03-01 豆友的一篇乐评小诗被拿来指认《夜之记忆》（实际是 2002 年西班牙油轮泄漏抗议歌曲） | 站内搜索/网页快照 | 三大禁曲 | 乐评是二次联想，不是作品出处 |
| **微博** | 被传"诅咒失踪"的初代网红陈珂后来在微博冒泡："我这不还活着呢吗" | 公开微博搜索 | 三大禁曲 | 核账号身份；截图留时间 |
| **小红书** | 2023 年一位宠物博主把自家猫挨个 P 到野生动物上→熊喵喵、刺喵、飞喵等；2025–26 经豆包、即梦等 AI 工具二次爆发 | 站内搜索/以图搜图 | 熊猫头 | 原始素材≠爆火时间 |
| **哔哩哔哩（B站）** | UP 主视频本体/章节/字幕/评论；早期"妄想症系列"用了《忏悔曲》英文名；观众评论与私信提供线索（木屋后记 2026-12-03 观众私信） | 视频页、公开评论 API（本 skill `awr get`）；私信由观众提供截图 | 全部、木屋女鬼后记 | 评论区神论与神线索并存；私信线索标明来源时间与置信度 |
| **YouTube** | 2010-05-18 上传的埃及 Arab Dairy 奶酪广告《Never Say No to Panda》原片（2010-05 首播、6 月戛纳银狮、9 月全球爆红） | 公开视频页 | 熊猫头 | 电视首播、上传、获奖、爆红四个日期要分开 |
| **抖音 / 腾讯视频** | 仅作传说仍在流传的样本："吓死 8000 个日本人""贴吧最恐怖的一张图，林中小屋" | 搜索页结果截图 | 木屋女鬼 | 转述不是证据 |
| **时光网 Mtime / 1905 电影网** | 百度百科"何亚东"词条引用的参考资料源 | 词条参考链接 | SCARSONG | 被引用≠真实 |

### 8.2 互联网记得的：档案、老站、老光盘

| 平台 / 资源 | 用来做什么（实际画面） | 获取 / 访问方法 | 期 | 坑与备注 |
|---|---|---|---|---|
| **Wayback Machine（web.archive.org）** | Flash8 分类/下载页快照（2005）；4399 页快照 `web.archive.org/web/20131231173435id_/http://www.4399.com/flash/119884.htm`；Kongregate 的 The Maze 页与评论页快照 `web.archive.org/web/20130715045654id_/http://www.kongregate.com/games/doopop/the-maze/comments/`（view-source）；Egloos 帖最后快照（2023-06-15）；旧 MIDI 站首页；公园旧官网废页 | URL/日期查；存档原文在 URL 里加 `id_` 并可用 view-source；批量走 CDX API（本 skill `detective wayback --prefix`） | SCARSONG、三男生、3D鬼打墙、木屋、广告小曲 | 存档有遗漏：MOP 网页 >95% 配图 404；找不到存档≠没发生 |
| **Internet Archive 数字馆藏（archive.org items）** | 光盘/软件合集：`Celebration Sounds`（ISO 484.0M，Added 2023-04-19，RetroCDROMISO，Scanner Internet Archive Python library 3.3.0，Download Options: ISO IMAGE）；400 多套老式 SF2 音源；Archive ISOs；MIDI 存档 | item 页看元数据→下载 ISO/ZIP；或搜 collection/identifier | SCARSONG、广告小曲 | Addeddate 是上传日不是 1998 发行日；看 Topics/Identifier/文件内版权页 |
| **DiscMaster** | 复古光盘/镜像文件检索：按精确文件名、大小、时长搜出 `Celebration Sounds`；显示 Publisher、ZIP 大小/MD5、文件列表与时间 | 网页搜索（复古蓝白界面） | SCARSONG、广告小曲 | 索引来自网友上传镜像；以光盘内文件时间/内部文本表/版权页为准 |
| **闪吧 Flash8.net** | 2005 年中文 Flash 素材站音效库：`片头音乐类-恐怖惊险`，编号 43927–43942 一批 16 个文件；页头 "Flash8.net 音源音效…"；`恐怖惊险-SCARSONG` 页显示 MP3 下载 2876Kb、电信/网通镜像、时长 2:02；同批还有 SCARY1(22 秒)、MUSIC2(59 秒)、Hella… 等 | 站点改版/下架→Wayback 快照 | SCARSONG | 素材站是搬运/压缩者不是作者；`Flash 8` 被平台误当歌手名；8.3 截断名是破案钥匙 |
| **Egloos（이글루스）** | 韩国第一代博客：原帖 `MadMonkey.egloos.com/604459`，2004-07-01 23:10，正文与图片上传记录（文字先发、图 12 分钟后补）；母本 640×480/237,368 字节 | 平台 2023-06-16 关停清空→只看 2023-06-15 完整网页存档 | 木屋女鬼 | 抢救性存档；帖主 MadMonkey；把鬼故事当虚构配文处理 |
| **Kongregate** | The Maze 全球首发页 `kongregate.com/games/doopop/the-maze`（Presented by Doopop，Survive the horrors…）；2013-07 评论区：raffidebest5 2013-07-11 "I think the fool is you and the world is the labyrinth."；Darklink_BR 07-10 "reached floor 50 and still haven't found the fool and the world." | Wayback 快照 + view-source 看原始 HTML 评论 | 3D鬼打墙 | 评论是灵感源头不是事实；与 2013-07-15 4399 上架时间对照（早 4 天） |
| **4399 小游戏** | 游戏页 `www.4399.com/flash/119884.htm`（2013-07-15 上架、大小 9983K、英文名 The Maze、标签 Unity3D、介绍语"可能是史上最恐怖的 3D 迷宫跑酷游戏"）；服务器路径保留 2013-07-13 编辑抓包与 `20130715` 工作目录 | 页面已下线→Wayback 快照；服务器原始文件与海外原版逐字节/哈希比对 | 3D鬼打墙 | 宣传语是编辑随手写的；版本没被改靠哈希 |
| **猫扑 MOP / 里屋论坛** | 老网友称 2006 年在猫扑见过；里屋 Wiki 记录"里屋早年到 2014 年的全部数据丢失"（欠费/ISP/老旧等多种说法）；MOP 2021 停止发帖、Wayback 抓到的 MOP 页面 >95% 配图 404 | Wayback、里屋 Wiki、老用户硬盘收藏；语料征集页呼吁上传猫扑/天涯/西祠/水木老 txt | 三男生表情包 | 数据没了是客观结论；别把"服务器没了"当阴谋 |
| **巴哈姆特（台湾电玩社区）** | 2012-08 帖子找到全网最高清母本 320×240、23,578 字节；同秒上传 4 张恶搞图，带大陆论坛水印；图床不缩放不压缩 | 站内/网页搜索；跨海峡搜索关键词 | 三男生表情包 | 水印说明图包混收两岸论坛；图床保真让母本多活十几年 |
| **老图床 / 老视频站** | 优酷旧版播单（2008 年创建"看完两女一杯以后的反应"等）**恢复 127 支远古宿舍自拍**；土豆/酷六/六间房已清空；人人网/校园网消散；韩国早期图床（听写 SayClub 等）倒闭清空 | 旧版播单页/转码存档；站内搜索；Wayback | 三男生、木屋 | 找到同类视频但都不是这三人→负面证据入账；原站名 ASR 不确定 |
| **高登讨论区 / hkfreezone.com / bbs.kyohk.net** | 张学友名场面截图 2007 年在高登小范围流传；木屋图 2008-02 香港论坛上传记录：`.gif`、640×480、476.5KB、thread/viewthread 日期 Feb 5/7/9, 2008 | 网页搜索快照/搜图结果 | 熊猫头、木屋女鬼 | 文件名/尺寸/日期是可用旁证；原帖可能失效 |
| **公园旧官网废页 / 韩国报纸旧库 / KBS** | 1998 年拍摄现场照（屋顶蓝头影视灯、围观村民）；2003-10-23 旅行作家李惠淑（听写）同屋 45° 照片与报上原话；KBS《传说故乡》1998-07-21《竹鬼》 | Wayback 旧官网、报纸数字档案/旧报库、剧集资料 | 木屋女鬼 | 报纸照比游客快门早 19 天，可精确对照；文艺描述≠物证 |

### 8.3 技术 / 数据集 / 音源 / 音频识别

| 平台 / 资源 | 用来做什么（实际画面） | 获取 / 访问方法 | 期 | 坑与备注 |
|---|---|---|---|---|
| **GitHub** | ① FFmpeg/FFmpeg 提交历史：`commit bc35df2`（Matthew Heaney，ubutux committed on Jun 25, 2013；docs/APIchanges 写入 `lavf 55.10.100`）；② ComMU-code（pozalabs/ComMU-code，NeurIPS'22）；③ lucasnfe/adl-piano-midi（ADL Piano MIDI，11,086 首）；④ shiehn/chord-melody-dataset（MusicXML）；⑤ MIDI Repos Batch1+2 扫出 14,625 个 .mid | 网页看 repo/commit；clone/下载 zip；代码搜索 | SCARSONG、广告小曲 | commit 日期是版本活跃窗；数据集数量自己脚本统计 |
| **FFmpeg 官网（ffmpeg.org）** | 看库/版本记录，确认 `Lavf55.10.100` 只在 2013-06-24 18 点→06-25 22 点约 28 小时存在 | 官网 + GitHub commits | 广告小曲 | 只能证明由哪版工具编码，不能严格证明创作时间 |
| **Hugging Face Datasets** | `asigalov61/Pub-Piano-MIDI-Dataset`（Pub Piano MIDI Dataset，English/public-domain，97.2 MB，cc-by-nc-sa-4.0）；`MidiCaps`（428 MB 全量扫描 168,385 tracks）；ComMU 数据集 | 网页 dataset card→Files/Download；API/CLI/脚本下载 | 广告小曲 | 体积大、许可各异；必须写清扫描阈值与命中数 |
| **老式音源库（SF2 等，Internet Archive 400+ 套）** | 对还原音频做谐波/频谱比对：`EAWpats.sf2` 的 `acpiano`（字幕：由 **Eric A. Welsh** 制作；RMSE 1.24 dB、r=0.9798；对比项还有 AWE32.sf2、TimGM6mb.sf2、8MBGMGS.sf2、WalkBand、PianoCompanion、PerfectPiano、Suggester2 等）；发现 2002 年更新把第 7 采样区音域上提半音 | Internet Archive 搜 soundfont/sf2 收藏批量下载；解包 APK 内置 SF2 | 广告小曲 | 音源匹配只证明"用了这个音色库"，不等于作者；同一音源无数人可用 |
| **AcoustID + Chromaprint fpcalc** | 开源音频指纹识别：官网 acoustid.org（95.1M 指纹、链接 MusicBrainz）；注册应用拿 API key；`fpcalc.exe audio_material.mp3` 输出 DURATION=18；`node scan_corpora_summary.js` 调 AcoustID API v2 lookup → `status: ok, results: []` | 注册应用/申请 key（非商业免费）；下载 fpcalc.exe；API v2 lookup | 广告小曲 | 数据库未收录→0 结果；可用已知样本做阳性对照（脚本里 positive control） |
| **AudioTag.info** | 上传 `audio_material.mp3`→人机验证→识别 18 秒区间→`No results found` | 网页上传，需过人机验证 | 广告小曲 | 别把样本上传到不可信服务；无结果≠不存在 |
| **MidiShow** | 搜 MIDI 曲库（无命中） | 网页搜索/下载 | 广告小曲 | 公开 MIDI 覆盖有限 |
| **Lakh Clean / Archive ISOs / DiscMaster / ComMU 等扫描集** | 终端输出：GitHub MIDI Repos → 14,625 `.mid`；ComMU + adl-piano + Lakh Clean + Pub-Piano → 50,785 `.mid`；shiehn MusicXML + DiscMaster + Archive ISOs → 13,484 files；Hugging Face MidiCaps（428MB 全量）→ 168,385 tracks；**全部 hits≥0.80: 0**；总计约 24.7 万条记录、>16 万首唯一曲目，0 命中 | 下载各数据集/镜像，用 `fpcalc.exe`+自写 Node 脚本批量比对 | 广告小曲 | 0 命中要写明库清单、阈值、去重口径；"约 247,000 indexed records (>160k unique)"是画面原数 |

### 8.4 广告 SDK / APK / 本地取证脚本

| 平台 / 资源 | 用来做什么（实际画面） | 获取 / 访问方法 | 期 | 坑与备注 |
|---|---|---|---|---|
| **Pangle（字节跳动穿山甲）** | Pangle 官网（Ad Network of TikTok for Business）；SDK 渲染器 JS：`renderer_v1.js (ad-pattern v1)`、`fallback.js`、`row_index.js`，`function getMockDefaultMaterial(e,t,n)` 按素材类型返回 mock 默认素材；缺背景音时去同一固定 CDN 地址读 `audio_material.mp3` | 官网看说明；下载 APK/SDK 解包/读渲染器 JS；PowerShell `curl.exe -sI` HEAD 查 CDN：`sf3-fe-tos.pglstatp-toutiao.com/obj/ad-pattern/static/audio_material.mp3` → `HTTP/2 200`、`content-type: audio/mpeg`、`content-length: 289965`、`Last-Modified: Mon, 08 Aug 2022 11:33:55 GMT`、`etag`、`x-kfc-cachekey: …/ad-pattern/static/audio_material.mp3` | 广告小曲 | 页面最早可见/上传时间是不晚于锚点；内网元数据外部拿不到 |
| **10 款主流编曲 App 的 APK 安装包** | 屏幕列出：和弦派（chordmate.apk 185.8MB）、随身乐队 WalkBand、完美钢琴 PerfectPiano、Piano Companion、Suggester2、Chordbot（12.4MB）、EasyBand、Chord Tracker、BandLab、Music Studio 等；终端 `Loaded 10 Android APK packages from .\apks\`，逐个提取 SF2/DMSF 与样本，输出 MISMATCH（如 chordmate: PianoPreview.dmsf 44.1kHz stereo 3 splits；WalkBand `instrument-0-0/0-1.sf2` B4 RMSE 15.06/9.17dB；perfectpiano `instrument-8-1.sf2` r=0.9452 B4 RMSE 9.17dB） | 应用商店/APK 下载→解包→找 assets 里的 sf2/dmsf→`node audit_10_mobile_apps.js` | 广告小曲 | 现代 App 2023 年后上线，时间线本身排除；APK 大；比对要看同音区频谱不是听感 |
| **本地取证脚本（自写）** | 画面里的脚本：`node verify_early_dates.js`（[CDN HEAD] Pangle audio_material.mp3 Last-Modified 2022-08-08；[BILI API] Earliest video sighting pubdate 2023-04-19；Hypothesis #1 "Piano No.1"、#2 "America" 2024 等）；`node audit_10_mobile_apps.js`；`python inspect_mp3_hex.py`（ID3 TSSE → `Lavf55.10.100`、Xing/Info、LAME3.9 帧头）；`python compare_00_and_21_textures.py`（SHA-256 相同、Absolute Pixel Diff=0、RGB min/max/mean 0/16/2.72、Black Mirror Hypothesis REJECTED）；`fpcalc.exe` + `node scan_corpora_summary.js` | PowerShell/Node/Python 自写；保留命令与输出截图；本 skill `detective inspect/compare/wayback/sources` 是这些步骤的封装 | 全部 | 哈希/像素差 0 是硬证据；编码器版本时间是推论；脚本要标注输入与参数 |

### 8.5 现实世界：地图、名录、目击

| 平台 / 资源 | 用来做什么（实际画面） | 获取 / 访问方法 | 期 | 坑与备注 |
|---|---|---|---|---|
| **图寻 / Google Maps** | 图寻（Credit：不听摇滚的kiki）；手机 Google Maps 搜坐标 `35°20'10.7"N 127°02'53.0"E`（35.33631, 127.04806；Plus Code 82PX+G6F；Bongseo-ri / 潭阳郡）；街景、游客照、周边地图 | 图寻社区/Google Maps 网页或 App 搜坐标/Plus Code；图寻经验用于建筑/植被判读 | 木屋女鬼 | 2001 相机无 GPS→坐标靠推理再地图复核；地点在整修 |
| **韩国国家遗产厅（文化财厅）名录** | 列南部"竹林+茅草屋"古村，逐个在 Google Maps 比对：康津郡永郎生家（一字形平房不对）、宝城郡江谷村（有相似但不是同一栋） | 官方名录 + Google Maps 逐项 | 木屋女鬼 | 只列保护对象，未列入的不在册→名录查不到≠不存在 |
| **韩国本地博客与新闻图库** | 放弃失效的整图反搜→按"大竹林+折角型（ㄱ形）草屋"找结构特征；搜到 2017 年游客照（新茅草+黑石矮墙），对比左翼厨房/中间折角/右侧主屋与泥墙宽度 | 搜索引擎 + 本地博客/新闻图库关键词/图片检索 | 木屋女鬼 | 屋顶翻新改变颜色轮廓→以图搜图失效；改搜不变结构特征 |
| **人：当事人 / 原作者 / 观众 / 社区** | 吴虹飞 2009-08 发帖辟谣《嫁衣》；《妹妹背着洋娃娃》改词者 2010 承认是恶搞生日贺词；陈珂微博；暗黑吧科普文（刚子朋友"毕须博须A/毕老师"把熊猫脸换成金馆长，配字"刚子 is watching you"）；观众 2026-12-03 私信"原图直接搜图就能找到公园" | 微博/贴吧/评论/私信/公开征集；保存截图与时间 | 三大禁曲、熊猫头、木屋后记、广告小曲 | 一手认领/纠错最有力；匿名爆料（如"穿山甲内部亲戚"）只算 low 线索；收到新证就换源 |

---

## 九、获取资源的方法（通道、命令/工具、门槛）

> 按"从哪拿、怎么拿、拿不到怎么办"整理；每类都能在 8.x 表里找到对应平台。

### 9.1 公开网页直读：零门槛，但最容易被编辑与缓存误导
- 音乐平台（QQ音乐、网易云）：直接打开歌手/专辑/歌曲页，查页面自述与发行信息。**只当线索**。
- 百科/知道（百度百科、百度知道）：读词条正文、目录、参考资料、编辑/播报标记；知道要记提问/回答日期和答主。
- 贴吧/豆瓣/微博/小红书/B站/YouTube：站内搜 + 搜索引擎 `关键词 + 站点名`；贴吧旧帖另走 9.6 自写回捞脚本。
- 读页三件套：① 页面日期/作者/站内 ID；② 原始图片/文件名/尺寸；③ 对照同页引用源。**截屏留存**（视频里大量截屏是最终证据）。

### 9.2 Wayback / 旧网页存档：站改版、关停后的第一选择
- 查法：`https://web.archive.org/web/*/<url>` 选日期；要**原 HTML**（保留链接、评论、文件名）用 `web.archive.org/web/<YYYYMMDDhhmmss>id_/<原URL>`，必要时 `view-source:`（视频中 Kongregate 评论与 4399 页都是这样读的）。
- 批量：CDX API（`detective wayback URL --prefix --all`），按 digest 看内容版本簇。
- 实例：flash8.net 2005 分类页；4399 2013-12-31 快照；Kongregate 2013-07-15 快照；Egloos 关停前一日快照；公园旧官网废页；旧 MIDI 站首页。
- 失灵：MOP 网页 >95% 图 404；贴吧/微博不靠 Wayback 靠站内；**抓不到时记录"已查、无存档"**。

### 9.3 下载原始文件：母本、音轨、ISO、APK、数据集
- **图片母本**：从存档帖原图/原图床直接下载；看像素尺寸、文件大小、EXIF；例：巴哈姆特 320×240 23578B；Egloos 快照 640×480 237368B。或用 `detective inspect` 读 EXIF/哈希/调色板。
- **音频**：下载原始视频/音频；广告小曲用 `curl.exe -sI` 找 CDN 直链再下 `audio_material.mp3`（289,965 字节）；检查采样率/声道/码率/编码器。本地转写可用 faster-whisper（medium/small）。
- **光盘 ISO**：Internet Archive item `Celebration Sounds`（ISO 484MB；Download Options: ISO IMAGE；另有 zip 377.05MB MD5 `5280d3b8ca624381d90172a65b51179a`）；挂载/解包后读 AIFF/WAV、内部文本表、版权页、EULA。**看内部文件创建时间（1998-05-07 17:15）与磁盘目录（8.3 截断）**。
- **APK**：应用商店/第三方站下载 10 款编曲 App（几十至 185MB）；解包取 assets 里的 sf2/dmsf；也可以从 APK 里读广告 SDK 的 `renderer_v1.js`。
- **音源库/数据集**：Internet Archive 下 400+ 套 SF2；GitHub `git clone`/zip 下 adl-piano-midi、ComMU-code、chord-melody-dataset、MIDI repos；Hugging Face 下 Pub-Piano-MIDI-Dataset（97.2MB）、MidiCaps（428MB）。注意许可与磁盘/内存。

### 9.4 解包 / 反编译 / 逆向：从成品里读"作者留下的字"
- **网页广告渲染器 JS**：Pangle `renderer_v1.js (ad-pattern v1)`、`fallback.js`、`row_index.js` → `getMockDefaultMaterial()`；找到 `audio_material.mp3` 固定 CDN 路径与 `x-kfc-cachekey`。可用 APK 反编译或网页资源下载。
- **游戏包**：解包 assets（45 个 3D 网格、编号 1–20、贴图、音效、数据表）；用 IL2CPP/汇编工具看 RVA；自写 `compare_00_and_21_textures.py` 做逐像素差、暗部均值；源码 `enemyIndex*level`/数组长度推根因。
- **MP3 十六进制**：`inspect_mp3_hex.py` 读 ID3 TSSE `Lavf55.10.100`、Xing/Info、LAME3.9 帧头；`strings`/容器魔数可批量看。
- **光盘内部文本表**：MD5/加密的万圣节模块解包得到 30+ 曲目名与 `Created By / Modified By`；制作人签名 `OH-Multimedia`、`Rochelle Lynas - Arc Media Inc.`；内部曲目 `Scary Music 3`。
- **EXIF/后期痕迹**：Sony DCR-PC115 手持式；EXIF 2003-11-04 16:01:47；次日 19:22:06 用 Photoshop 7.0 最高质量 12 保存；PS 保存会改变文件指纹。本 skill `detective inspect` 可读常见 EXIF/文本字段。

### 9.5 HTTP 头 / API / 在线识别服务
- **CDN HEAD**：`curl.exe -sI https://sf3-fe-tos.pglstatp-toutiao.com/obj/ad-pattern/static/audio_material.mp3` → `Last-Modified`、`content-length`、`etag`、`x-kfc-cachekey`；用来锁定"最晚何时已上传"与原始文件字节数。`verify_early_dates.js` 同时查 `[BILI API]` 最早视频出现日期（pubdate 2023-04-19）排除编曲 App。
- **GitHub commits**：查 FFmpeg 版本字符串对应日期：`docs/APIchanges` 中 `lavf 55.10.100` 出现在 commit bc35df2（2013-06-25 提交，变动行标记 2013-06-24~25），仅 28 小时窗口。
- **AcoustID**：申请 API key（非商业免费）；`fpcalc.exe` 提取 Chromaprint 指纹；请求 API v2 lookup；结果 `status: ok, results: []`。
- **AudioTag.info**：网页上传 `audio_material.mp3` → 人机验证 → 识别 18 秒区间 → `No results found`。
- **MidiShow**：站内搜 MIDI。
- **范围**：所有 API 免费公开/注册即可；不涉及付费墙。

### 9.6 自写脚本做批量与穷尽检索（"0 命中"也写进回执）
- `verify_early_dates.js`：CDN HEAD + B站公开 API 找最早出现视频 → 排除 2023 后 App/AI。
- `audit_10_mobile_apps.js`：批量读 10 个 APK → 提取 SF2/DMSF → 输出每个的频谱指标与 MISMATCH。
- `compare_00_and_21_textures.py`：读两张 RGBA 贴图 → SHA-256 比较 → 逐像素差 → 暗部均值/RGB 范围 → `REJECTED (Contains non-zero corridor floor & arch template)`。
- `fpcalc.exe` + `scan_corpora_summary.js`：对 4 组语料逐库扫描并汇总命中数：GitHub MIDI Repos 14,625；ComMU+adl-piano+Lakh Clean+Pub-Piano 50,785；shiehn MusicXML+DiscMaster+Archive ISOs 13,484；HF MidiCaps 168,385（428MB 全量）→ 都 `hits>=0.80: 0`；总览 `~247,000 indexed audio/MIDI records (>160k unique) → MATCH COUNT = 0`。
- 贴吧旧帖回捞：拉当天活跃老吧友 → 半个月恢复 200+ 帖 → 按配图尺寸扫 → 4 条漏网 → 前推 28.6 小时。
- 老 QQ 表情包（EIP）拆包：200+MB → 8851 张图逐一比对 → 0 命中。
- MD5 直查图床/秒传：用文件哈希去打各平台图床；`curl` 看响应头 `Server: NWS5`、`Content-Length: 11657`、`Last-Modified: Tue, 20 Oct 2026 20:15:30 GMT`、`X-Info: real data` 等（QQ 官方云图床亮绿灯；注意 URL 未在画面完整显示）。
- 图片取证/色谱：逐行色温曲线（136–144 行暖黄峰）；GIF 256 色抖动残差；真实色数 ~4 万/7 万像素；USB1.1 蓝色插值伪影；352×240≈VCD；640×480 母本。
- 本地识别：faster-whisper/Whisper（本 skill 复核用）；OCR（tesseract/rapidocr）可读画面字幕与终端，是二次复核不是 UP 原工具。

### 9.7 向人要：评论区、私信、原作者、公开悬赏
- 发帖/评论区问：UP 在视频结尾征集"当年在穿山甲接过曲库的老哥/原作者认领"；在熊猫头视频评论区感谢指正并换源。
- 观众私信：木屋女鬼后记 2026-12-03 观众指出"原图直接以图搜图就能找到公园"，UP 复判后公开承认绕远路并致谢。
- 原作者：吴虹飞 2009-08 发帖、改词作者 2010 发帖、陈珂微博现身；这类一手声明优先级最高。
- 社区致谢：图寻"不听摇滚的kiki"；早期摸排线索的网友（广告小曲简介）。

### 9.8 拿不到的原因分类（写进报告）
| 原因 | 例 | 处理 |
|---|---|---|
| 平台关停/清空 | Egloos 2023-06-16；MOP 2021 停发帖、里屋 2014 数据全丢；土豆/酷六/六间房清空；韩国老图床倒闭 | 找最后 Wayback 快照/老用户硬盘；如实写"原始存档大概率灭失" |
| 内网/私有元数据 | 穿山甲内网元数据；买断作曲者姓名 | 到公开技术天花板就结案并公开悬赏 |
| 身份不可知 | 1998 光盘买断配乐的作者；2005–08 宿舍拍照三人 | 区分版权方/上传者/作者；保留"当事人认领"可能 |
| 搜索口径限制 | 全球 MIDI 库 16 万首 0 命中 | 写清库名、阈值、去重口径；不把"没搜到"写成"不存在" |
| 人机验证/限流 | AudioTag 上传需人机验证；贴吧回捞要限速 | 低并发、留间隔、记录 boundary |

---

### 9.9 贴吧：网页层 WALL_CAPTCHA 与 aiotieba 客户端接口（2026-12-20 实测）

- 网页层：`awr.py get https://tieba.baidu.com/f?kw=失传媒体吧`、`?kw=失传媒体`、`/f/search/res?ie=utf-8&qw=...` → 均 `ok=false, stop_reason=WALL_CAPTCHA`。`https://tieba.baidu.com/p/<tid>` 多数能经 AWR get 读到楼层（如 p/9119929862 27 条、p/9447909928 210 条），但个别帖也会 WALL_CAPTCHA。
- 找帖层：DRL/AWR 自带的 `scripts/adapters/baidu/research_tieba_aiotieba.py`（aiotieba 4.8.4，自动用 bundled runtime reexec）走贴吧客户端接口：
  - 吧首页线程：`--action threads --forum 失传媒体 --page 1 --limit 20 --output-dir DIR` → 实测 19 条，字段 `tid/title/reply_count/last_reply_at`；可翻页 pn。
  - 吧内搜索：`--action search --forum 失传媒体 --input "求" --page 1 --limit 30 --output-dir DIR` → 实测 ok，返回候选（`tid/title/text`）。
  - 读具体帖：上面拿到的 tid → `awr.py get https://tieba.baidu.com/p/<tid> --format json --budget 100 --max 120 --full --no-cache --save out.json`。
- 边界：客户端接口也可能遇验证码/登录/限流；`status=ok` 不保证该帖已解决，搜索候选可能少而偏；这解决的是“无须浏览器地找帖子+读多数帖”，不等于贴吧全部反爬归零，绝不可伪造全吧浏览。


## 十、七期平台/资源使用清单（一眼复现）

| 期 | 主要平台与资源（按使用顺序） | 关键获取动作 |
|---|---|---|
| SCARSONG | QQ音乐歌手页 → 百度百科（+参考资料：QQ音乐/时光网/1905）→ 网易云对照 → 听感比对（Halloween/Exorcist/Styx《Castle Walls》）→ Wayback 闪吧 flash8.net（2005 分类/下载页）→ GitHub FFmpeg commits → DiscMaster/Internet Archive `Celebration Sounds` ISO → 解包内部文本表 → 商标数据库/光盘 EULA | 网页读→快照→下载 ISO→读 AIFF/内部表/版权页；`detective sources --query SCARSONG` |
| 三男生表情包 | 百度贴吧旧帖（脚本回捞 200+）→ 百度图片服务器编号 + QQ 本地 MD5 → QQ 官方云图床（HTTP 头）→ 老镜像 EIP（8851 张）→ 巴哈姆特 2012-08 帖 → 优酷旧版播单（127 支）/土豆/酷六/六间房 → Wayback MOP/里屋 Wiki | 脚本回捞旧帖、MD5 查图床、拆 EIP、跨海峡搜图、读 HTTP 头 |
| 三大禁曲 | 百科词条（百度百科）→ 2007 百度知道帖 → 全球音乐数据库 → 豆瓣 2008-03-01 乐评 → 百度知道机翻页面（HTML 源码）→ 网易云/音乐平台评论（@SNH48）→ 吴虹飞发帖/微博陈珂 → 1936 美国报刊营销史 | 找最早文本、看 HTML 机翻、作者一手辟谣 |
| 3D鬼打墙 | 4399 页（Wayback 快照 + 服务器 20130715 工作稿）→ Kongregate 首发页/评论页快照（view-source）→ Internet Archive 官方安装包 → 解包资产/数据表/IL2CPP 代码/贴图 → 百度知道 2014-04-04 → 贴吧假图（太阳/月亮）→ Kongregate 评论 raffidebest5 2013-07-11 → 苹果商店手游版 | Wayback 快照、view-source 评论、解包/逐像素脚本、哈希比对 |
| 广告小曲 | Pangle 官网 + renderer JS/CDN → FFmpeg 官网 + GitHub FFmpeg commits → 10 款编曲 APK → Internet Archive 400+ SF2（EAWpats.sf2/acpiano）→ GitHub MIDI repos + Hugging Face Pub-Piano/MidiCaps/ComMU + ADL Piano/Lakh/Archive ISOs → MidiShow/AudioTag/AcoustID → 结尾公开征集 | HEAD 查 CDN、APK 解包、SF2 频谱比对、数据集/指纹库批量扫描 |
| 熊猫头 | 相册网站（2007-08-06）/高登 → ACFUN/猫扑/百度魔兽世界吧/李毅吧 → 百度知道 2012-06-21 → 英文赛事资料（更正 2010-01-19 vs Orlando Jordan）→ YouTube Arab Dairy 广告《Never Say No to Panda》→ 百度贴吧暗黑破坏神吧科普文（刚子/毕须博须A）→ 小红书 2023 → 豆包/即梦 AI | 按"原始画面/上传/梗化/入熊猫头"四层定年；读吧内科普、广告原片、博主主页 |
| 木屋女鬼 | Egloos 原帖（2023-06-15 存档）→ EXIF（Sony DCR-PC115 / 2003-11-04 16:01:47 / PS7.0 次日 19:22:06）→ 韩国老图床/指纹公网 0 → 图寻 + Google Maps（35.33631,127.04806）→ 国家遗产厅名录 → 韩国本地博客/新闻图库 2017 游客照 → 公园旧官网废页 1998 片场照 → 韩国报纸旧库 2003-10-23 报道 → KBS《传说故乡·竹鬼》→ hkfreezone/bbs.kyohk 2008 记录 → 观众私信 | 抢救存档、读 EXIF、图寻推断、Google Maps、名录、旧官网/旧报库、原图反搜 |

---

## 十一、画面/原声重核后的专名纠正表（ASR 误听 vs 屏幕实证）

| ASR 旧听写（勿再使用） | 画面/OCR 核实结果 | 出处 |
|---|---|---|
| "Q&A音乐" / "Flash 8 是歌手" | **QQ音乐**；`flash8` 是歌手栏里的名字，简介"flash8，代表作《SCARSONG》" | xq 60s |
| "马克凯文 / 熬家梦眼 / 敖家萝魔" | 百度百科：**Mark T. Kevin（本名何亚东）**、专辑 **《敖家梦魇》**、2016-05-12、上线 QQ音乐/虾米音乐；所谓香港网剧词条同名词（虚构） | xq 100/160/180s |
| "Diskert Master" | **DiscMaster**（复古光盘/软盘镜像检索库） | xq 700-840s |
| "AMI"（出版商） | **Arc Media Inc.**（多伦多；商标 ARCMEDIA 申请序号 #76056816）；光盘《**Celebration Sounds**》 | xq 720/840/860s |
| "Share Linus" / "OH Multimedia" | 文件标记：**Created By: OH-Multimedia**；**Modified By: Rochelle Lynas - Arc Media Inc.**；版权页 Arc Media Inc. | xq 820/840/860s |
| "EAW...ACPNotionPan" | **EAWpats.sf2** 的 **acpiano**（由 **Eric A. Welsh** 制作）；对比库含 AWE32.sf2、TimGM6mb.sf2、WalkBand、PerfectPiano 等 | HZ 200s |
| "AQUS ID" | **AcoustID**（+ Chromaprint `fpcalc.exe`，API v2 lookup） | HZ 268/272s |
| "ADL Piano / Pub Piano / MIDI Camps / MUZIXXML / MIDI Show / Audio Tango" | GitHub `lucasnfe/adl-piano-midi`；Hugging Face `asigalov61/Pub-Piano-MIDI-Dataset`；GitHub **ComMU-code（pozalabs）**；GitHub **shiehn/chord-melody-dataset（MusicXML）**；**MidiShow**；**AudioTag.info**；Hugging Face **MidiCaps**；Lakh Clean；Archive ISOs；DiscMaster | HZ 250-274s |
| "和弦派/随身乐队等 10 块（10款）" | 10 款 App：和弦派 chordmate、WalkBand、PerfectPiano、Piano Companion、Suggester2、Chordbot、EasyBand、Chord Tracker、BandLab、Music Studio 等（终端 `Loaded 10 Android APK packages`） | HZ 48/54s |
| "Dope"（游戏团队） | **Doopop**；游戏 **The Maze**；全球首发站 **Kongregate**；4399 页英文名 The Maze | Fi 100/120s |
| "2013-06/07 官方 APA 文件" | Internet Archive 找回的 2013 年 8 月官方安装包（按上下文为 APK/安装包；片名与文件名以原片为准） | Fi 155-165s 附近（字幕 160s） |
| "金献坤 / 金馆长真名" | 演员真名 **崔成国**（视频直接辟谣"金献坤"） | g7 100-115s |
| "老黑/教皇" 的日期说 2009-09-01/10 | 画面上方勘误覆盖层：**"注意：根据热心观众勘误 本场比赛发生于2010年1月19日 教皇对阵Orlando Jordan 这里引用了错误的网易新闻来源 非常抱歉"**；同一帧底部旧字幕仍留着"真正日期在9月1日"（旧稿残留），**以勘误覆盖层与 UP 评论区说明为准**：1月19日录制、2月11日播出、已换源。 | g7 180s |
| "埃及乳制品公司" | **埃及 Arab Dairy** 的 **Panda 奶酪**广告《**Never Say No to Panda**》，2010-05 首播/05-18 YouTube/06 戛纳银狮/09 全球爆红 | g7 160-400s、540s 贴吧科普文 |
| "三男生图最早是 TTT/小吧主带头" | 2011-05-03 贴吧帖原文具体 ID 听写不清；保持"有人求图、吧内群聊刷屏"即可，别写死 TTT | z6 20-60s |
| "礼物服务器 / 2014 老站" | 猫扑 **里屋论坛**：里屋 Wiki 记"里屋早年到 2014 年的全部数据丢失"；MOP 2021 年停止发帖、Wayback 配图 >95% 404 | z6 480s |
| "Agros / Iglos" | **Egloos（이글루스）**；原帖 `MadMonkey.egloos.com/604459`，2004-07-01 23:10 | hN 100/200s |
| "Sony DC-R PC-115 / PS7.20" | **索尼 DCR-PC115 竖握式**（Handycam，1.5MP；字幕）；**Photoshop 7.0** 打开/保存 | hN 260/300s |
| "台阳郡京城面凤期 / 竹林公园名不确定" | Google Maps：**35.33631, 127.04806**（35°20'10.7"N 127°02'53.0"E，Plus Code **82PX+G6F**，潭阳郡 **Bongseo-ri** 一带）；不要写死公园名 | hN 660s |
| "崔承国/崔成国" | 崔成国（视频字幕/原声均用此名；ASR 偶作崔承国） | g7 |

> 用法：手册正文（§一–§七）保留方法；遇到专名、平台、资源获取，**以 §八–§十一 与 `detective sources` 为准**。新案例先跑 `detective sources --query <线索>` 看"这个线索历史上是在哪个平台、用什么方式拿到的"。

## 十二、2026-12-20 实测复现：哪些线真能跑、哪些必须改道

> 依据：按 7 期原题用原始线路逐条发真实请求，原始回执在 `bili-detective/repro/probes.jsonl`，逐条结论在 `bili-detective/复现实验报告-2026-12-20.md`。实测环境：Windows + Python requests（UA Chrome/131）+ yt-dlp，VPN/TUN 开启；时间 2026-12-20 14:40–15:05 CST。`detective sources` 已把这些实测写进各条的 `access`/`caveat`（共 **59 条**，新增 `musicbrainz`、`wikipedia`、`jina_reader`、`drl_websearch`、`openstreetmap`、`lostmedia_wiki`、`mnbvc_wiki`、`qq_qpic`、`kbs_busan_1998`、`apk_mirror_9k9k`、`cr173_eip`、`apkpure_direct`、`scrapling_tier`、`cloakbrowser_tier`、`common_crawl`、`shazamio`、`maze_of_darkness_official`、`eawpats_archive`、`ia_soundfonts_500`、`midicaps`）；14:40–15:05 之后又据 lostmedia wiki 线索补测三男生线：QQ 图床、巴哈姆特单帖、老贴吧帖、老百度知道问题。
>
> 状态标记：✅ 直接可复现（本次拿到预期内容）｜🟡 需改道（按调整后的路可复现）｜🔴 自动路径不可用（需人工浏览器/代理或原文已变）｜⬜ 本次未验证（不当作已保证）

| 期 | 线路 / 关键端点 | 实测结果（2026-12-20） | 结论 / 调整 |
|---|---|---|---|
| SCARSONG | **QQ音乐搜索建议 API** `https://c.y.qq.com/splcloud/fcgi-bin/smartbox_new.fcg?key=SCARSONG&format=json`（Referer y.qq.com） | 200，624B：`song.itemlist` 含 `SCARSONG`/`flash8`（docid 262648394, mid 001FSHXr0VTlHX）；旧 `client_search_cp` 返回 500 | ✅ 用 smartbox_new，不再用旧接口 |
| SCARSONG | **网易云搜索 API** `https://music.163.com/api/search/get/web?s=SCARSONG&type=1&limit=10` | 200，8,880B，命中 SCARSONG | ✅ |
| SCARSONG | **百度百科**：direct / Jina / AWR get | direct 403（2,453B 验证页）；`r.jinaai.cn`：有效词条可读（《世界三大禁曲》27,235B、崔成国 70,446B）；`Suspense opening/20263962` 直读 Jina 404，但 **AWR get** 返回 200（文档 1,801 字），实际取到 `Suspense opening_百度百科` 的 Wayback 快照（工具栏 1 capture, 24 Jan 2022） | 🟡 直连不行：先 `awr.ps1 get <baike URL>`（自动走 generic_article/jina/Wayback），或 `r.jinaai.cn/<有效URL>`；已删/改名条目改 Wayback |
| SCARSONG | **GitHub FFmpeg commit** `api.github.com/repos/FFmpeg/FFmpeg/commits/bc35df2` | 200，6,051B，信号含 `lavf`、`55.10.100`、`2013` | ✅ |
| SCARSONG | **Wayback Flash8 条目页**（视频地址栏 `http://www7.flash8.net/fx/2/43942.shtml`，工具栏 4 captures 2007） | CDX 精确/前缀查询为空；`archive.org/wayback/available` 空；`/web/20070425/...` 404；大范围/正则 CDX 出现 503 Temporarily Offline 或超时 | 🔴 旧链当前不可靠 → 改走 DiscMaster；Wayback 只保留作旁路 |
| SCARSONG | **DiscMaster** `GET /search?q=Celebration+Sounds` → `/browse/27595/Celebration%20Sounds.iso/pc/sounds/aiff/hallowen` | 200/4,239B → 200/15,835B：目录列出 25 个 AIFF，含 **`scarsong.aif` 2m2s、5.2 MiB、1998-05-07**、`haunting.aif`、`scary1.aif`、`laugh*.aif` 等；/pc 下还有 `readme.txt`（1998-05-05）、demos/program/xtras | ✅ 完整可复现（不需要下载整个 ISO 即可核对目录与元数据） |
| SCARSONG | **Internet Archive metadata** `https://archive.org/metadata/CelebrationSounds` | 200/4,163B JSON：identifier `CelebrationSounds`，title `Celebration Sounds`，date 1998，collection `cdromsoftware/cd-roms/vintagesoftware`，13 个文件；**ISO 475,590,656 B，MD5 `8fecca263b25c0200308fd9f9c82f1de`**；服务器 ia801608.us.archive.org | ✅（metadata/详情页 200；ISO 大文件未下载验证） |
| 三男生表情包 | **百度贴吧** direct / AWR get / 老帖 | direct 403；AWR get `暗黑破坏神吧` 200/6,597 字 article；**老帖 `tieba.baidu.com/p/1066922189` AWR get → ok=true，root_comment 50 条** | 🟡 直连不行：用 AWR get；具体旧帖 ID 由 DRL websearch / Lost Media CN Wiki 找到；旧帖回捞脚本 ⬜ 未复跑 |
| 三男生表情包 | **巴哈姆特** direct / Wayback / Jina（编码） | 直连 forum.gamer.com.tw TLS EOF、http 被断；Wayback availability 空；**把内层 `&` 编码成 `%26` 后 `r.jinaai.cn/https://forum.gamer.com.tw/G2.php?bsn=12259%26sn=4306` → 200/5,936B**，Title「【心得】我...我只是想證明一轉也能打贏二轉。」Published Time **2012-08-20T11:57:01+08:00**（文章即三男生图所在帖）；www.gamer.com.tw 首页 Jina 仍 CAPTCHA | 🟡 单帖可复现（Lost Media CN Wiki 给出链接）；直连+首页不行；若原 URL 带 & 必须编码为 %26 |
| 三男生表情包 | **QQ 云图床 gchat.qpic.cn（MD5寻址）** | `GET https://gchat.qpic.cn/gchatpic_new/0/100000-0-1B9AE1047C6A49AA88359917097D6097/0` → **200 image/jpeg、11,657B**；下载字节 MD5 = URL 中 32 位 ID（完全一致）；`Last-Modified: Tue, 20 Oct 2026 20:15:30 GMT`、`server: ImgHttp3.0.0`、`x-info: real data`，与视频里 QQ 云图床 HTTP 头吻合；**HEAD 返回 400（必须 GET）** | ✅ 已复现（Lost Media CN Wiki 给出该 URL）；只能证明字节存在/最后修改时间，不直接证明最早作者 |
| 三男生表情包 | 百度知道老问题（Lost Media CN Wiki 给的 `zhidao.baidu.com/question/475446301.html`） | **AWR get → ok=true，article 3,769 字**，标题《一张搞笑的3个学生盯着电脑看表情夸张的图片_百度知道》（直连搜索页空响应） | 🟡 用 AWR get 抓具体问题页；需先由搜索/websearch 找到 question ID |
| 三男生表情包 | **cr173.com 老QQ表情/EIP镜像（视频 200MB zip 来源）** | 页面 `https://www.cr173.com/soft/46055.html`（搞笑QQ群动态表情，200/34,699B GB2312）、`/soft/35356.html`（猥琐男张富贵qq表情全集，200/35,186B）；`GET https://www.cr173.com/down.asp?id=46055` → 302 到 `cz.197942.com/dx/soft3/qqdtgifbq.zip`，**200 zip 1,579,946B，MD5 b9b17f59afa89b6629441a521f5431e8**（与视频截图指纹一致；40 项、35 GIF）；`id=35356` → `wsnzfgqqbq.zip` **3,396,379B，MD5 a6bd0c2e36e8ca53ced92a71c03863d8**（与视频一致；98 项、94 GIF） | ✅ EIP 镜像路线复现成功（本回实下 2 批并核 MD5，其余多批未逐一下载）；zip 内有 .url 快捷方式不要点，只解图做比对 |
| 三男生表情包 | **优酷反应视频播单（替代源）/ 2008 原 127 支播单** | `so.youku.com/search_video/q_…` 200 但仅 1,901B JS 跳转壳；`www.youku.com` 200/236,246B；websearch 找到 `https://list.youku.com/albumlist/show/id_5009756.html` → **200/24,485B**，页面含《2 girls 1 cup (两女一杯）观后反应2》（`v.youku.com/v_show/id_XNDYyODAwODg=.html`）等反应视频 | 🟡 同类优酷播单可读；视频里 2008 年创建的 127 支原播单 ID 本轮没定位到，不算原线复现；韩国老图床仍 ⬜ |
| 三男生表情包 | **候选播单与 360doc 核对** | `list.youku.com/albumlist/show/id_51438644.html` → **200/25,491B**，标题《人虫小人物》，与两女一杯无关；`360doc.cn/article/1732153_109371889.html` 是搜索结果里的反应视频合集页，但 requests SSL 连接失败未取正文；优酷搜索仍需滑块，原 127 支未定位 | 🟡 排除一个错误候选；360doc 未验证 |
| 三男生表情包 | **旧优酷 Open API 测试** | `GET https://openapi.youku.com/v2/searches/video/by_keyword.json?client_id=eab6c5f589febec2&keyword=scary` → HTTP 200，JSON `error.code=1005`、`description=Client id invalid`；现官方文档在 cloud.youku.com（如 `/docs?id=150`，要注册应用 Key） | 🔴 博客里的公开 demo client_id 已失效；原 127 支播单仍未拿到 |
| 三男生表情包 | **lostmedia.wikidot.com** / **mnbvc.org wiki**（websearch 找出的社区史料） | lostmedia 案例页 `/sushesannanjingyatupian` → 200/133,114B（含 2012-08-20 巴哈姆特 320×240/23578B 线索）；MNBVC `/wiki/doku.php/liwu:2014_server_dispear` → 200/19,582B（里屋 2014 数据全丢） | 🟡 可读的二手索引，回原帖/原图核实；另 websearch 搜到 vgover 2026 报道称三男生图已被认出（深大「荔园晨风」2007），属视频之后的新线索，尚未独立核实 |
| 三大禁曲 | **百度百科**（Jina/AWR） | Jina 200/27,235B《世界三大禁曲》含 忏魂曲/黑色星期天；AWR get 200/23,233 字 | ✅（或 🟡 用 Jina/AWR 而不是直连） |
| 三大禁曲 | **MusicBrainz API** | `recording:"Gloomy Sunday"` 200/11,356B 命中；`recording:"Deliver Me"` 200/10,850B 命中 | ✅ 用 MusicBrainz 核对"真实存在的录音"；注意限速 1 req/s |
| 三大禁曲 | **豆瓣** search + 吴虹飞日记 | `douban.com/search?q=夜之记忆` 200/16,099B 含 夜之记忆；`site.douban.com/widget/notes/384878/note/43375023/` 200/66,711B 含 嫁衣 | ✅ |
| 三大禁曲 | **百度知道** direct / Jina；**微博** search | Zhidao 搜索 200 但 0B（空/防爬）；Jina 115B 无内容；`s.weibo.com/weibo?q=...` 200/9,834B 但缺关键词（登录/空壳） | 🟡/🔴 改搜索引擎快照或 AWR get 具体问题页；微博需登录→用快照/原帖截图 |
| 3D鬼打墙 | **Wayback 4399** `web/20131231173435id_/http://www.4399.com/flash/119884.htm` | 200/25,852B：标题 `3D鬼打墙,3D鬼打墙小游戏,4399小游戏`；大小 9983K、日期 2013-07-15、英文名 The Maze、Unity3D/跑酷、介绍语命中 | ✅ |
| 3D鬼打墙 | **Wayback Kongregate** 首页/评论 | 首页 `web/20130715000000id_/.../games/doopop/the-maze` 200/141,332B（Doopop/The Maze）；评论 `web/20130715045654id_/.../the-maze/comments/` 200/232,287B，含 raffidebest5 评论 `I think the fool is you and the world is the labyrinth.` 与 `floor 50...haven't fount the fool and the world` | ✅ |
| 3D鬼打墙 | Internet Archive 官方包；百度知道 2014-04-04 帖 | IA advancedsearch `doopop` 的 3 条命中均非该游戏（mazeof-darkness 等）；旧安装包未定位、未解包复跑；百度知道具体帖未复跑 | ⬜ 口播里的"官方安装包"这条本次未验证，不能当保证；4399+Kongregate 已足够复现核心证据链 |
| 3D鬼打墙 | **9k9k 手游网 The Maze 页面（第三方 APK 线索）** | 直连 4,321B JS 反爬页；经 `r.jinaai.cn/https://m.9k9k.com/game/381871.html` → **200/21,039B**，标题「The Maze迷宫游戏-The Maze3d鬼打墙迷宫游戏手机版下载安装2026-9k9k手游网」命中 The Maze/doopop；gamedog 经 Jina 返回 Verification/CAPTCHA | 🟡 第三方 APK 线索页可读（包名 com.doopop.themaze 见搜索摘要）；非官方源，不执行未核验 APK；另 apkpure/apkcombo 直连 Cloudflare 403、apkcube 200 是 CF 挑战页，Chordbot/PerfectPiano 下载未复现 |
| 广告小曲 | **Pangle 官网 / CDN audio_material.mp3** | `https://www.pangleglobal.com/` 200/240,101B（pangle.io SSL 失败，别用）；CDN HEAD 200：当前 **Content-Length 272,970、Last-Modified Fri, 18 Dec 2026 09:56:39 GMT、ETag "0fcea3ff01ef9760c6434c6616766d1d"、x-kfc-cachekey http://pinner-imgserver.byted.org/ad-pattern/static/audio_material.mp3**；GET 200 audio/mpeg（读到 202,943B 是采集上限） | 🟡 URL 仍活但**内容已变**（视频里 2022-08-08 11:33:55 GMT / 289,965B 已不存在当前头）→ 复现旧音频必须用旧 APK/SDK/存档；CDN 头不是稳定指纹 |
| 广告小曲 | **FFmpeg 官网 + GitHub commit API** | ffmpeg.org 200/97,166B；commit API 200 含 lavf/55.10.100 | ✅ |
| 广告小曲 | **Hugging Face / GitHub 数据集** | `huggingface.co/datasets/asigalov61/Pub-Piano-MIDI-Dataset` 200/109,289B（Pub-Piano/Piano）；GitHub API：`lucasnfe/adl-piano-midi` 200、`pozalabs/ComMU-code` 200（**正确 owner 是 pozalabs，旧写 pozalabs- 是 404**）、`shiehn/chord-melody-dataset` 200 | ✅（注意 ComMU owner 改正） |
| 广告小曲 | **AcoustID / Chromaprint fpcalc / AudioTag / MidiShow** | acoustid.org 200/30,309B；audiotag.info 200/73,085B；GitHub `repos/acoustid/chromaprint/releases/latest` → v1.6.2，下载 `chromaprint-fpcalc-1.6.2-windows-x86_64.zip` (1,817,825B) 并运行 `fpcalc.exe -json` 实测 ok（当前 CDN 音频 duration 17.00s、返回 fingerprint）；无 key 调 API v2 lookup 返回 400 `missing required parameter "client"`；`www.midishow.com/` 与 `/search/result?q=scary` 均 403，Jina 返回 Cloudflare CAPTCHA | AcoustID 本地指纹 ✅ + 官方试用 client key `FvN0FgjKhAc` 实测 API v2 lookup → 200（status=ok, results=[]）✅；AudioTag 站点可达但需人机验证（未上传）；**AudD 替代实测**：POST api.audd.io（api_token=test）对示例 URL 返回 success（Tears For Fears，timecode 00:57），但对当前广告音频 17s/裁剪10s WAV 均 200 status=error code300（fingerprint failed）；MidiShow 经 CloakBrowser wait30000 ✅ |
| 广告小曲 | **APKPure 直链 APK 下载 + 解包** | 页面 apkpure.com/apkcombo 直连与 Jina 都是 Cloudflare 403/CAPTCHA，但 `GET https://d.apkpure.com/b/APK/<pkg>?version=latest`（浏览器 UA + Referer apkpure.com）→ 302 到 data.winudf.com：**PerfectPiano `com.gamestar.perfectpiano` → 200/70,467,755B**（与视频 OCR 的 perfectpiano.apk 大小完全一致）；ZIP 3,402 项，含 **6 个 assets/soundbank/instrument-*.sf2**（instrument-0-0.sf2 17,056,606B、instrument-0-1.sf2 19,058,198B、0-10、0-19、0-38、0-39）与 143 个 MIDI；**Chordbot Lite `com.chordbot.demo.gui` → 200/12,388,056B**（96 项，assets/instruments.eas、chordbot.db、chordbot.swf，无 sf2/dmsf/wav/mid） | ✅ 至少 2 款 APK 完整下载+解包复现；另 d.apkpure 头：WalkBand `com.gamestar.pianoperfect` Content-Length **76,705,283B** 与视频 walkband.apk 76,705,283B 完全一致（下载卡住未完整解包）、Piano Companion `com.binitex.pianochords` 29,632,475B、BandLab `com.bandlab.bandlab` 95,598,865B XAPK；The Maze `com.doopop.themaze` APKPure 404；其余 APK + 400+ SF2 全量 + 16 万首扫描未复跑 ⬜ |
| 广告小曲 | **ShazamIO 无账号音频识别（AudioTag 替代）** | 独立 Python 3.12 venv `bili-detective/repro/venv_shazam`：`pip install shazamio`，`from shazamio import Shazam; await Shazam().recognize(path)`；当前 `audio_material_current.mp3` → 正常返回 `matches: []`；10s WAV → `matches: []`；正控 `audd_example.mp3` → `matches: 7`、`track.title=Everybody Wants To Rule The World (Alternative Single Version)`、`subtitle=Tears for Fears` | ✅ 识别通道可用、无账号；广告音频无匹配（不等于音频不存在）；AudioTag 网页上传仍需人机验证 |
| 广告小曲 | **AudioTag API v1.0 端点（无 key 边界）** | 文档：`POST https://audiotag.info/api`（无尾斜杠），`action=identify` + file + `apikey`（在 `https://user.audiotag.info` 注册后 API keys 取 active key；免费 API 约 3 小时/月）。实测无 key POST → **200 JSON `{"success":false,"error":"api key invalid or empty"}`**；带尾斜杠 `/api/` → 404 空体 | 🔴 端点已定位/实测，但无 active key 不能识别；网页上传仍要人机验证；ShazamIO 替代已通 |
| 3D鬼打墙 | **Maze of Darkness 官方 IPA 已下载（Doopop / Unity）** | 来源：`iklassika.ru/app.php?id=42360` → 200/56,921B，`handleDownload` 指向 `https://archive.org/download/random-ipa-collection/random-ipa-collection/com.doopop.darkrun_1.1_ios-4.3_maze_ee25c589.ipa`；curl 下载 → **21,377,935B**，MD5 `1f916737c0158d73721f7f0d92085cee`，ZIP 152 项；`iTunesMetadata.plist`: itemName **Maze of Darkness**、bundleVersion **1.1**、artistName **doopop**、itemId 671666006；Info.plist: CFBundleIdentifier **com.doopop.darkrun**、MinimumOSVersion 4.3；含 `Data/Managed/UnityEngine.dll`、`Assembly-CSharp.dll` 与 `Data/Raw/01…22.png`。辅证 4pda 200/237,373B（附件 20.39MB）、appdb 200/24,245B、soft112 200/144,292B | ✅ 官方 iOS/Unity 原包实下并解包核验；Android com.doopop.themaze 是第三方移植/改包，不是官方原包；只解包不安装 |
| 广告小曲 | **EAWpats 源补丁集（eawpats.zip）** | `https://datajake.braillescreen.net/SoundfontFiles/` → 200/1,953B 列出 `eawpats.zip`；curl 下载 → **32,032,699B**，ZIP **382 项 / 348 个 .pat**，根目录含 **`acpiano.pat`**、acbass.pat、acguitar.pat 等 + default.cfg/changelog.txt；musical-artifacts.com 搜索见 EAWpats.sf2（32.7MB，第三方将 eawpats 转 SF2），该站直接请求 403 | ✅ 视频点名的 EAWpats 源补丁 `acpiano.pat` 已实下（是 .pat 不是 SF2）；SF2 再打包版本未下；全量频谱未跑 |
| 广告小曲 | **Internet Archive 500 Soundfonts Collection** | `archive.org/metadata/500-soundfonts-full-gm-sets` → 200 JSON；描述为 500 个 GM-compatible SF2；核心 `500_Soundfonts_Full_GM_Sets.zip` **39,422,208,513B（约 39.4GB）**、`!SF2info.txt` 1,094B、torrent 190,949B；server ia800401.us.archive.org | 🟡 源定位/元数据实测；单一 39.4GB ZIP 未整包下载，全量 400+ SF2 频谱未跑 |
| 广告小曲 | **IA 500 SF2 zipviewer 实测** | 给 ZIP URL 末尾加 `/` → 302 到 `ia800401.us.archive.org/view_archive.php?...`，页面 **200/242,600B**，解析出 **500 个 .sf2 链接**并存 `repro/sf2/ia_500_sf2_listing.tsv`；取最小 `Bass_aCoUsTiCbAsS.sf2` → 200，**26,034B**，头 `RIFF….sfbk`，MD5 `14aac07092d04543d8e719bd5a34c8d7`；另有 `2MBGMGSMT.sf2` 2,090,170B | 🟡 500 个文件名已列、1 个最小 SF2 已下并验头；39.4GB 整包/全量频谱未跑 |
| 广告小曲 | **MidiCaps 数据集（Hugging Face）** | `GET https://huggingface.co/api/datasets/amaai-lab/MidiCaps` → **200/1,493B**（id amaai-lab/MidiCaps、downloads 1027、license cc-by-sa-4.0、size_categories 100K<n<1M）；`/api/datasets/amaai-lab/MidiCaps/tree/main` → **200/794B**：README.md 3,943B、**midicaps.tar.gz 1,622,239,748B（约1.62GB）**、**train.json 428,237,966B**；README 称 **168,385 个 MIDI** 文件及 captions/features（检索摘要另见 Lakh MIDI 176,581、ADL Piano 11,086） | 🟡 16 万曲库定位+元数据实测；1.62GB 整包与全量扫描未跑 |
| 广告小曲 | **WalkBand / Piano Companion 实际解包** | WalkBand `com.gamestar.pianoperfect` → curl 完整下载 **76,705,283B**（与视频一致，SHA-256 b554f78b43cc5ece…），ZIP 3,061 项，**17 个 `assets/soundbank/instrument-*.sf2`**（0-0 17,056,606B、0-1 19,058,198B、0-10/19/24/25/27/32/34/36/38/39、128-0…128-4）；Piano Companion `com.binitex.pianochords` → 29,632,475B，ZIP 1,711 项，**1 个 `res/raw/instruments.sf2` 11,449,072B** | ✅ 完整下载+解包；已完整解包 4 款（PerfectPiano/Chordbot Lite/WalkBand/Piano Companion） |
| 广告小曲 | **其余 6 款 APK 解包（共 10 款实下）** | ① ChordMate 和弦派 `com.zhanyin.chordmate` → 105,791,241B / 2,618 项，含 **`assets/flutter_assets/assets/dmsf/PianoPreview.dmsf` 3,263,642B** 与 `Metronome.dmsf` 24,092B（与视频点名 PianoPreview.dmsf 对应）；② Suggester Lite `com.mathieurouthier.suggester.lite` → 50,232,861B / 955 项，**6 个 assets/sf2/*.sf2**：piano.sf2 32,827,554B、rhodes.sf2 12,860,054B、strings.sf2 12,717,822B、b3.sf2 5,696,534B、fulltines-lite.sf2 5,569,366B、guitar.sf2 985,406B；③ BandLab XAPK `com.bandlab.bandlab` → 95,598,865B，base apk 67,099,373B / 1,993 项，仅 `res/raw/media_buffer_ms.mp3`，无 sf2/dmsf（另 3 个 config APK）；④ EasyBand `com.easyband` → 71,927,475B / 1,246 项，无 sf2/dmsf；⑤ Chord Tracker `jp.co.yamaha.emi.chordtracker` → 94,729,100B / 3,469 项，无 sf2/dmsf；⑥ Music Studio Lite `com.xewton.musicstudiolite` → 6,286,468B / 300 项，无 sf2/dmsf | ✅ 10 款安装包均已实下并解包清点（其中 Music Studio 为 Lite、Suggester 为 Lite，Suggester full 直链 403）；仍未重跑 400+ SF2 / 16 万曲目全量频谱 |
| 通用 Cloudflare | **Scrapling 隐身/CF 求解层（插件自带 vendor/runtime/scrapling 0.5.1）** | fast 模式实测 MidiShow 返回 Cloudflare `Just a moment...`（body 5,773B，text 仅 16 字）；`--mode stealth --solve-cloudflare --timeout 180`：MidiShow 仍“请稍候…正在进行安全验证”（body 44,981B，text 308 字）；APKPure stealth 超时；APKCombo 错误URL页曾过 CF 得 200 但标题 `Page not found`，搜索页仍挑战 | 🟡 已接入可用：命令 `python scripts/runtime/research_scrapling.py --url URL --output-dir DIR --mode stealth --solve-cloudflare --timeout 180`；**不能只看 status=ok / exit=0，要看标题/正文是否为真内容**；MidiShow 仍 🔴 |
| 通用 Cloudflare | **CloakBrowser 隐身 Chromium（插件自带 v0.6.3）** | `python scripts/runtime/research_cloakbrowser.py --url <URL> --output-dir DIR --wait-ms 30000 --timeout 150`：MidiShow root → title「MidiShow - 领先的MIDI音乐交流与下载网站」text_chars 3,542 html_len 668,465；`/search/result?q=scary` → title「# scary 搜索结果 :: MidiShow」text_chars 4,245 html_len 890,684；`--wait-ms 10000` 仅 title「请稍候…」65 字（等 30 秒才过）。APKPure 页面 30s 仍挑战（60 字）；APKCombo 该 URL 为 404 | ✅ **MidiShow 从 🔴 转 ✅（需等足约 30s）**；推荐 Cloudflare 站点先试 CloakBrowser wait-ms 30000，再看 title/text_chars 判真假；Youku 搜索页滑块：CloakBrowser humanize=True + Playwright 手工拖 `#nc_1_n1z` 到 x≈767 → `验证失败(error:zfqzRk)`（headless）；再装 `cloakbrowser-human 0.1.0`，`launch(headless=False, human_preset="careful")` 拖 x≈337→591.5 → 仍 `验证失败(error:WCPNk)`，仍需人工滑块/更强行为层 |
| 熊猫头 | **Wikipedia API / YouTube / 百度百科 / 小红书 / 贴吧** | zh.wikipedia API `list=search` 对 金馆长对金馆长对金馆长/旺角卡门/崔成国 均 200 命中正确标题（注意繁简，先 search 再取 extracts）；`yt-dlp ytsearch3:"Never Say No to Panda Arab Dairy"` 返回 3 条结果；百度百科崔成国 Jina 200/70,446B；小红书搜索页 Jina 200/7,702B（标题“熊喵喵 - 小红书搜索”）；贴吧见上（AWR get 可用） | ✅/🟡 都可用（直连失败用 AWR/Jina/yt-dlp；Video 页面以 yt-dlp 搜索） |
| 木屋女鬼 | **Egloos Wayback** | CDX `url=madmonkey.egloos.com/604459` 200/227B 1 条；`web/20230615id_/http://madmonkey.egloos.com/604459` 200/29,882B 含 604459 | ✅ |
| 木屋女鬼 | **Google Maps / OSM** | `google.com/maps/search/35.33631,127.04806` 200/216,716B；Nominatim reverse 200/763B（未解析到 Bongseo 关键词，需核对返回地名） | ✅（地图页可达；坐标以 Google 为准） |
| 木屋女鬼 | **釜山日报 1998-07-21《KBS2 传说故乡 '죽귀'》报道** | `GET https://www.busan.com/view/busan/view.php?code=19980721000944` → **200/195,733B**，页面标题含 `[방송] KBS2 전설의 고향 '죽귀'`，关键词 `죽귀`/`전설` 命中 | ✅ KBS 1998-07-21 播出史的报纸数字档案可复现 |
| 木屋女鬼 | **OhmyNews / Farmstay 韩国旅游新闻**（确认公园名与拍摄地） | `https://m.ohmynews.com/NWS_Web/Mobile/at_pg.aspx?CNTN_CD=A0002004847` → **200/126,223B**，含 `죽귀/대밭/흉가`（文章写《전설의 고향》‘죽귀’在此拍摄、竹林中仍留有作布景的废屋）；`https://www.farmstay.co.kr/index.php/village/A40780/places/2351` → **200/287,760B**，含 `죽귀/대나무/전설`（30年竹林、KBS-TV 外景地）；公园名 `담양군 금성면 대나무골 테마공원`；sweetit.co.kr/11037707 只返回 2.5KB JS 壳 | ✅ 公园身份/拍摄地可复现（二手旅游页，韩文）；老官网 `www.bamboopark.co.kr` 现超时/SSL 失败，但 Wayback `web/20020926021207id_/http://www.bamboopark.co.kr/` → 200/7,473B title『대나무골 테마공원』（提到 2002-04 YTN《여행 스케치》在此拍摄）；2012-04-23 快照仅 394B frameset；潭阳郡官网旅游页 200（地址 담양군 금성면 비내동길 148、홈페이지 www.bamboopark.co.kr）；**每日新闻 imaeil.com 2007-04-04** `https://www.imaeil.com/page/view/2007040407162961237` → 200/102,393B，title「`30년간 가꿨더니 손님맞을 만큼 우거져` 대나무골 신복진 씨」，description 明确该公园是《전설의 고향-죽귀》《여름향기》《다모》等拍摄地；**일요신문 `?ac=article_view&entry_id=28777` → 200/79,662B**，作者 이혜숙 여행작가，正文列《전설의 고향(죽귀)》等拍摄作品，meta article:published_time **2003-11-23T00:20:03+09:00**（视频听写为 10-23，页面元数据显示 11-23 → 以页面为准并记差异）；**ko.wikipedia API** `전설의 고향 - 1998년` → 第6话《죽귀(竹晷)》방영일 **1998-07-21**、극본 김성중、연출 강일수 |
| 木屋女鬼 | **hkfreezone.com thread-908155-1-1.html（Wayback）** | CDX 多次抓取；`web/20071130175829id_/http://www.hkfreezone.com/thread-908155-1-1.html` → **200/33,208B**，标题「1分中搵到美女,強人! - 趣味圖庫 - 寫意論壇」，正文含 `http://www.fcee.cn/bbs/attachments/month_0707/20070717_2c2a457103d789681491VE1zyb9Q47Lw.gif`；2008-10-11 快照 13,934B 已无该图 | ✅ 论坛帖记录可复现；bbs.kyohk.net 见下行 Common Crawl |
| 木屋女鬼 | **Common Crawl 2008-2009（bbs.kyohk.net）** | index `CC-MAIN-2008-2009-index` 查 `bbs.kyohk.net/archiver*`/`archiver/tid*` 可返回 200；data.commoncrawl.org Range 取 WARC，`archiver/` 解出 43,286B；枚举并扫了 49 个 `archiver/tid-*.html`（tid-10032…226729）搜 `20071118/b57363/三男/驚訝` 均 0 命中；索引大分页多次 504 | 🟡 替代存档路线通、目标帖未定位；49 页不是全量 |
| 木屋女鬼 | **Wayback CDX 恢复 + kyohk 线程页扫描（未完成）** | `showNumPages=true`（url=bbs.kyohk.net/archiver/，prefix，filter statuscode:200，collapse urlkey）→ 200，numpages=15；拉取 `limit=10000` → **200 / 1,208,740B**，存 `repro/commoncrawl/kyohk_wayback_archiver.json`：**10,000 行 = tid 页 6,238 + fid 页 3,729 + forum 32 + root 1**，时间 2006-12-18 至 2008-09-05。异步抓 tid 页时 Wayback 大量 SSL/限流：10 workers 500 条仅 26 成功/474 失败，0 命中；单条重试仍 SSL 失败 | 🟡 CDX 清单已拿到，正文扫描未完成、目标仍未定位；下次可降并发/重试 |
| 木屋女鬼 | **kyohk 两批定向扫描（均无命中）** | ① 先扫 `200711–200803` 的 **109** 个 tid 快照（3 workers、4 次重试）：完成 109、失败 48、命中 0；② 再扫 `tid 95000–105000` 的 **78** 个快照（2 workers、3 次重试）：完成 78、失败 44、命中 0。失败主要仍为 Wayback 429/SSL；结果存 `repro/commoncrawl/kyohk_priority_scan.json`、`kyohk_tidrange_scan.json` | 🔴 仍未命中；两批不是全量（清单 6,238 个 tid 页），不能当不存在 |
| 木屋女鬼 | **kyohk 串行限速补扫（更稳）** | 搜索建议单连接 1 req/s、每主机约 3s；改为单线程 + `sleep(3)`、429 尊重 Retry-After/退避，补扫 tid 90000–110000 中未覆盖的 **51** 个快照：**OK 41、失败 10、命中 0**；保存 `repro/commoncrawl/kyohk_tidrange2_scan.json` | 🟡 限速明显降失败率；仍未命中、未全量 |
| 木屋女鬼 | **kyohk 主论坛 viewthread.php 清单 + 小批扫描** | Wayback CDX prefix `bbs.kyohk.net/viewthread.php`：`numpages=55`；拉 10,000 行 → 200/1,366,743B（`repro/commoncrawl/kyohk_viewthread_cdx.json`，9,999 行，URL 如 `viewthread.php?tid=539666&extra=page%3D1&`）。完整帖页含 `<img>` 比 archiver 更适合找图。单线程 2.5s 实测：① `200801–200803` 10 个 → **OK 10/10、命中 0**；② `tid 95000–105000` 47 个 → **OK 38、失败 9、命中 0** (`kyohk_viewthread_scan_early.json`、`kyohk_viewthread_scan_tidrange.json`) | 🟡 新路线已开、扫了 57 个成功快照无命中；清单远未扫完 |
| 木屋女鬼 | 公园旧官网废页/韩国报纸旧库（其他） | 本次未逐项复跑 | ⬜ 未验证；方法见 §九，需人工浏览器/存档 |
| 通用回退 | **DRL websearch** 多后端 | `python scripts/drl.py websearch "巴哈姆特 2012 三人 惊讶 表情 贴吧" --limit 5 --save out.json` 返回 ok=true，provider=bing_cn，5 条；provider_health 记录 ddg CAPTCHA | ✅ 可作直连失败回退；中文长查询分词差，缩到 2–4 个关键词 |
| 通用回退 | **r.jinaai.cn** | example.com 200；百度百科有效词条 200 大段；小红书搜索 200；巴哈姆特单帖（内层 &→%26）200/5,936B；www.gamer.com.tw 首页与 MidiShow 返回 Cloudflare CAPTCHA | 🟡 有用但非万能；URL 自带参数要编码；判断响应是否为真内容而非只看 200 |

### 本次因瓶颈做的脚本/手册调整

1. `research_provenance_trace.py` 的 `wayback_query` 增加 **3 次重试 + 2s/4s 退避**（仅对 429/500/502/503/504 与连接/读超时），返回 `attempts`；实测中 CDX 503/超时是主要不稳定源，大范围/正则查询建议先缩小 `from/to` 或改用已知快照 URL。
2. `RESOURCE_MAP` 从 39 条增到 **44 条**：新增 `musicbrainz`、`wikipedia`、`jina_reader`、`drl_websearch`、`openstreetmap`；并把上述实测 200/403/404/变更写进 `access`/`caveat`（QQ 搜索建议 API、网易云 API、ComMU owner、Pangle CDN 当前头、DiscMaster 路径、IA ISO 大小/MD5、Wayback 快照 URL、AWR get 可读贴吧/百科等）。
3. 手册 §八/§九 的平台表保留"视频里用过的"，§十二 明确标注**今天的可复现状态**；SKILL.md 增补"实测复现"摘要与直连失败的回退规则（Baidu 系 → AWR get / Jina / Wayback；境外论坛 → 人工浏览器/搜索快照；CDN → 不把可变头当永久指纹；脚本自动重试）。

*手册完。*
