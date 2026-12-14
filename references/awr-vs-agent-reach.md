# AWR vs agent-reach：逐平台能力对照

> 用途：两个 skill 覆盖大量重叠平台。**重叠不等于等价**——同一个平台，两边拿到的深度不同。
> 本表据 `agent-reach channels` 的能力声明（2026-12-12 实测输出）与 AWR 的适配器清单整理。
> 标「AWR 强」不是自夸，是据 AWR 已有脚本的具体能力；标「reach 强」的，AWR 该补。

## 一、agent-reach 更强、AWR 该补的

| 平台 | agent-reach 的动作 | AWR 现状 | 差距 |
|---|---|---|---|
| **xueqiu 雪球** | `quote` / `search` / `hot_posts` / `hot_stocks` | 只有 `research_xueqiu_quote.py`（quote） | **缺 search、hot_posts、hot_stocks** |
| **youtube** | `read` / `search` / `subtitle` / **`transcribe`**（Whisper 语音转文字） | 有 subtitle，无 transcribe | **缺 transcribe**（把无字幕视频转成文字） |
| **xiaoyuzhou 小宇宙** | **`transcribe`**（Groq Whisper） | **完全没有** | **缺整个平台** |
| **linkedin** | `jobs` / `read` | **没有** | 缺（需登录态才完整） |
| **boss 直聘** | `search` / `read` | **没有** | 缺（需登录态） |
| **xiaohongshu** | `comments`（带 limit 1..50，含已加载回复） | 有多个 xhs 脚本（含 SSR state、comments_guest） | 需实测谁更全 |
| **twitter/X** | `thread`（推文 + 回复树） | 有 `x_public`、`x_xcrap`、`x_gql_hash_discovery` 等 11 个 | 需实测 thread 树谁更全 |

## 二、AWR 更强、agent-reach 只能读公开页的

| 平台 | AWR 的独有实现 | agent-reach |
|---|---|---|
| **reddit 正文** | `reddit_post_body`（Arctic Shift posts 端点，拿 selftext + is_self + body_kind） | `public_web` 读页面文本，或 `opencli` 拿 post+top comments |
| **reddit 评论** | `reddit_light`（Arctic Shift/PullPush 评论树，22 条实测）+ `reddit_redlib` + `reddit_arctic_window` | opencli |
| **知乎** | `zhihu_question_answer_corpus`、`zhihu_comments`、`zhihu_proxy_window`、salt 等 8 个 | **无知乎** |
| **抖音 / 快手** | `douyin_*`、`kuaishou_*` | **无** |
| **微信** | `wechat_comment_jina`、`mp.weixin.qq.com` 专项、公众号正文 | **无** |
| **微博** | `weibo_jina_hotflow` 等 | **无** |
| **大众点评 / 什么值得买** | `dianping_*`、`smzdm_*` | **无** |
| **Bluesky / Tumblr** | 有 | **无** |
| **一手源** | GDELT / arXiv / PubMed / OpenAlex / SEC / WorldBank / Federal Register / XBRL | 只有 web |

## 三、两边都有、能力相当的

github、v2ex、bilibili、facebook、instagram、web 检索。

## 四、结构性差异（不是谁强，是定位不同）

| 维度 | AWR | agent-reach |
|---|---|---|
| **默认身份** | **匿名只读** | 匿名 + **可登录**（CloakBrowser + 会话复用） |
| **登录能力** | 无（`authorized` / `session` 桶是"用户自己授权"的入口，不是代登） | 有：`login <渠道>` 打开浏览器由用户本人登录，并把登录态复用到专用浏览器 |
| **专用浏览器** | 无（用 `browser_render` 的普通 headless） | **CloakBrowser**（反检测 Chromium） |
| **写操作** | 不做 | 不做 |
| **证据层** | **有**：逐句溯源审计、证据分级、红队盲审 | 无 |

## 五、这一轮补了什么

1. **`research_cloakbrowser.py`** —— 把 agent-reach 的 CloakBrowser（v0.6.3，Playwright 反检测 Chromium）封装成 AWR 的一个适配器，实测 example.com 通。
2. **`research_github.py`** —— GitHub 匿名 API（repo / file / issues / search）。
3. **`research_v2ex.py`** —— V2EX 公开 API（hot / node / topic / replies / user）。

## 六、还该补的（按可匿名程度排序）

| 优先级 | 项 | 可行性 |
|---|---|---|
| 高 | xueqiu `search` / `hot_posts` / `hot_stocks` | 匿名 API，可做 |
| 高 | youtube `transcribe` | 需 Groq/OpenAI Whisper key |
| 中 | xiaoyuzhou `transcribe` | 同上 |
| 中 | 小红书 comments 的 limit 与回复深度 | 需实测对比 |
| 低 | twitter `thread` 树深度 | 需实测对比 |
| 低 | linkedin / boss | 需登录态，超出匿名层 |

## 七、怎么用这张表

- 用户问「这个平台你们能读吗」→ 先看第一、二节。
- 用户问「为什么别人能读你不能」→ 看第四节：差别在**默认是否登录**，不在适配器数量。
- 要加某个平台 → 从第六节按优先级挑。
