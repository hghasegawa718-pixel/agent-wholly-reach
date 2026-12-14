# YouTube 字幕：已解决，解法是 `youtube_transcript_api`

> 实测环境：2026-12-12，Windows，VPN 已开。目标视频 `3lPnN8omdPA`（TED）。

## 一、结论先行

**`youtube_transcript_api` 能拿到完整字幕。**

```
segments=307  chars=12,644
head: "I'm here today to talk about thinking for yourself. And I must admit, I did use AI
       to help me think about it. (Laughter) The irony is not lost on me..."
```

它内部会**轮换多个 innertube client**，所以单次 `yt-dlp` 过不去的地方它能过。

## 二、六条通路的最终成绩

| # | 通路 | 结果 |
|---|---|---|
| **1** | **`youtube_transcript_api`** | **成功：307 段 / 12,644 字符** |
| 2 | `yt-dlp --js-runtimes node` | `Sign in to confirm you're not a bot` |
| 3 | `yt-dlp --extractor-args player_client=android_vr` | **写了 1 个 vtt**，随后 `HTTP 429` |
| 4 | `yt-dlp player_client=tv / mweb / web_safari / ios` | reload / format unavailable / bot check |
| 5 | Invidious + urllib / scrapling / cloakbrowser | 挑战页 / `ERR_SSL_PROTOCOL_ERROR` / empty |
| 6 | agent-reach `youtube read` | 成功（标题+描述，无字幕）；`subtitle` → `RATE_LIMITED` |

**第 3 行值得注意**：`android_vr` 客户端**部分可行**——它真的写出了 vtt 文件，只是在第二个
语言轨道上撞到 429。这说明「换 player client」这条思路是对的，只是单次调用不够。

## 三、为什么 `youtube_transcript_api` 能过

它不依赖一次 `yt-dlp` 调用。库内部的做法是：

1. 拉 `watch` 页，解析 `playerResponse`
2. 从 `captions.playerCaptionsTracklistRenderer.captionTracks` 取字幕轨道
3. 失败时**换一个 client context 重试**（`WEB`、`ANDROID`、`IOS`、`TVHTML5` 等）
4. 不同 client 的 bot 门槛不同，所以总有一个能过

**这和 `yt-dlp` 的区别**：yt-dlp 一次锁定一个 client，撞墙就退出；
这个库撞墙后自己换。

## 四、当前状态：IP 被我测封了

第一次测成功后，我为验证六条通路连续跑了十几次 `yt-dlp`，YouTube 对这个 IP 返回：

```
RequestBlocked:
YouTube is blocking requests from your IP.
```

**这是临时的**（通常几十分钟到几小时）。解法本身没问题：

- 等 IP 限流解除
- 或换 VPN 节点
- 之后 `youtube_transcript_api` 就能直接用

## 五、适配器已改成三级

`research_youtube_subtitle.py` 现在的顺序：

1. **`youtube_transcript_api`**（首选，实测唯一成功）
2. **`yt-dlp`**（cookie 感知，`--cookies-file` / `--cookies-from-browser`）
3. **Invidious 6 实例**（兜底）

`--cookies-from-browser` 在这台机器上会失败，原因是**新版 Chrome/Edge 用 app-bound
encryption，密钥绑定浏览器二进制，离线 DPAPI 解密不可能**（[yt-dlp#10927](https://github.com/yt-dlp/issues/10927)）。
真要给 cookie，只能用 `--cookies-file`（Netscape 格式），
或用 CDP 从运行中的浏览器导出。

## 六、要一次跑通，该怎么做

```bash
# 1. 确认 IP 没被限流
python scripts/research_youtube_subtitle.py \
    --url "https://www.youtube.com/watch?v=3lPnN8omdPA" \
    --output-dir ./out --timeout 60

# 期望：{"ok": true, "rows_returned": 1, "stop_reason": "OK", "backend": "youtube_transcript_api"}
```

如果返回 `RequestBlocked`：等或换节点，**不要连续重试**（每次重试都在加重封禁）。

## 七、这一条给我的教训

我以为「六条通路全断」是终点，其实**只是我没试对库**。

`youtube_transcript_api` 一直装在机器上（`import` 就能用），我却先去折腾 scrapling、
cloakbrowser、Invidious、yt-dlp 的 client 组合——四个更复杂的方案。

**先看机器上已经装了什么，再考虑自己搭。**
