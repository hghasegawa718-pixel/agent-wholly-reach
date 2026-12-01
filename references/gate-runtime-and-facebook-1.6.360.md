# 1.6.360 Scrapling 关卡运行时自修复与 Facebook 代理复核

本轮在 Facebook 公开帖子上跑必试关卡时，MCP 子进程立刻退出：`initialize` 返回 `ok=false`，随后写 stdin 报 `OSError [Errno 22]`。按错误追下去，vendored Scrapling MCP 在 Windows 上导入 `mcp.os.win32.utilities`，需要 `pywintypes`；默认解释器没有这个模块。这是工具环境问题，不是平台边界。

`scripts/research_scrapling_gate.py` 现在在启动 MCP 前用同一 vendored runtime 探测候选解释器（`sys.executable`、PATH 中的 python、当前 conda 前缀、用户目录下的 anaconda/miniconda），选第一个能同时导入 `pywintypes` 和 `scrapling` 的解释器，并把选中的文件 basename 记入关卡记录。用原先失败的系统 Python 直接重跑，得到 `gate_passed=true`、`method_count=26`、`missing_methods=[]`，证明修复有效。完整关卡记录含本机工具端点，留在包外，包内只放摘要和原记录 SHA-256。

## Facebook 匿名复核

同一帖子 `https://www.facebook.com/NASA/posts/1587860636042640` 在代理下 26 方法关卡通过后，移动页深度展开 48 次点击，只拿到 6 条回复和 10 条可见评论，`target_roots=0`。按既有 20 个根评 ID 做定向展开时，浏览器桥在 180 秒超时，没有新增结果。没有登录、Cookie、令牌、浏览器 profile，也不绕验证或轮换身份。

因此 Facebook 仍是 `complete=false`：公开移动页只能给有界样本，代理不能改变这条接口的登录边界。回执在 `assets/live-receipts-1.6.360/gate-runtime-and-facebook-1792b/manifest.json`。
