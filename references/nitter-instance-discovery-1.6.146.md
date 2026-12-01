# Nitter 实例自动探测与匿名边界（1.6.146）

本轮针对 X 公共镜像临时失效的问题，新增 `scripts/research_nitter_instances.py`，并让 `research_nitter_public.py` 支持 `--instance auto`。探测只发匿名 GET，不读 Cookie、令牌、浏览器 profile 或登录页；遇到 403、429、机器人检查、空正文和传输失败只记录，不重试、不绕验证码、不轮换身份。

## 实测（2026-11-21，本地代理 127.0.0.1:7890，仅作出口，不含凭据）

按公开账号 `OpenAI` 的 RSS 探测四个候选实例，四个都返回 HTTP 200 且有 17–20 条公开状态；选中 `nitter.mie.foundation`。原始回执在 `assets/live-receipts-1.6.146/nitter-instances/`：

- `instance-01.xml` 28,531 bytes，SHA-256 `c99c7e728fbfad699b2ed08a2641ace7ba01ecc30996e1ace7c81fb7afd59dd1`
- `instance-02.xml` 28,348 bytes，SHA-256 `0bed1b85c01b04c63ead86154fc27807c5f60dc09ce81a76e5c6b19641f50e55`
- `instance-03.xml` 27,984 bytes，SHA-256 `488d9d31bf729abd52435997b70a9acd644bfaa5cb8395f093a4faa718de9ba9`
- `instance-04.xml` 28,948 bytes，SHA-256 `bc769bc72ab2389715ffa00b9d4d0160a4325bee84075a971d498cf6c10f2000`

按查询词 `OpenAI` 探测同一批实例时，三个实例返回 19–26 条，`nitter.jaydenha.uk` 返回 HTTP 429 `RATE_LIMITED` 且正文 0 字节。该失败保留在 `assets/live-receipts-1.6.146/nitter-auto-search/instance-discovery/`，不自动重试。公共时间线自动选实例后读到 17 条唯一状态，公共搜索读到 26 条；RSS 没有 Load more 游标，因此 `stop_reason=END_OF_PUBLIC_WINDOW`。二者均为有界样本，`complete=false`。

## 用法

```text
python scripts/research_nitter_instances.py --handle OpenAI --output-dir <dir> --proxy http://127.0.0.1:7890 --insecure-tls
python scripts/research_nitter_instances.py --query OpenAI --output-dir <dir> --proxy http://127.0.0.1:7890 --insecure-tls
python scripts/research_nitter_public.py --mode timeline --handle OpenAI --format rss --instance auto --output-dir <dir> --proxy http://127.0.0.1:7890 --insecure-tls
python scripts/research_nitter_public.py --mode search --query OpenAI --format rss --instance auto --output-dir <dir> --proxy http://127.0.0.1:7890 --insecure-tls
```

`--instances` 可指定最多 12 个裸主机名；默认只探测上述四个已留回执的候选。`auto` 需要有效的 `--handle` 或 `--query`，探测结果目录写入 `instance-discovery/result.json` 和各实例原始字节。

## 边界

实例健康随时变化，探测只证明当时那一组 GET 的结果；RSS 窗口不包含置顶之外的隐藏、删除或限流状态，也不提供完整会话。镜像不解决 X 关注流、受保护推文或登录后搜索。候选列表不包含排名或推荐含义；429、403 与空正文都按接口状态记录。
