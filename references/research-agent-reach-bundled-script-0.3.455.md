# 0.3.455：补齐 AWR 公共检索调用器

Q3 逐站检索时发现 agent-wholly-reach/scripts/research_platform_search.py 调用 research_agent_reach.py，但 AWR 包内没有这个文件。结果是除 B 站/YouTube/Tumblr/微博外的 26 个强制来源统一返回 `no_result_file`，把脚本缺失误写成检索受阻。

修复：从 deep-research-loop/scripts/research_agent_reach.py 复制同版本文件到 AWR scripts 目录，SHA-256 `ad768d4b88a6d06263159db2896580a3629caf5ba8332494f67a31185dd1c9c3`。修复后同一平台检索返回 `RATE_LIMITED`，说明真实障碍是公共索引限流而不是本地文件缺失。不得把限流写成平台无相关内容。

本修复不读取 Cookie、令牌或浏览器 profile，不改变登录与验证码策略。
