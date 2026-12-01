# 已封装与未封装的工具

## 已在 deep-research-loop 1.5.5 插件包内

- Agent Reach 1.6.1、OpenCLI 1.8.7、aiotieba 4.8.4
- CloakBrowser Windows 二进制、Node.js 26.9.0、Playwright Node modules、FFmpeg/ffprobe
- yt-dlp 2026.8.19、requests/httpx/PyYAML/BeautifulSoup/lxml/pycryptodome/xhshow/xiaohongshu-cli 等 wheels
- 全部社媒适配器脚本与浏览器桥 `pw.mjs`

## 仍在宿主侧，不能打包

- REA MCP（逆向与浏览器场景证据）
- iab 浏览器桥、桌面桥、Codex app tools
- 网页搜索/抓取宿主能力
- 用户本地代理与网络出口

## 用户自行配置，不打包

- `OPENROUTER_API_KEY`（Qwen 备用整稿）
- `APIFY_TOKEN`、`CRAWLORA_API_KEY`（授权数据服务）
- 任何平台登录态、Cookie 或手机号验证码
