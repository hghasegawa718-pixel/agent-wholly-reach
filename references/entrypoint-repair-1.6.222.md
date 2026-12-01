# 入口精简修复记录（1.6.222）

四个 `SKILL.md` 入口在长期发版中被直接追加成纯变更日志，失去 YAML frontmatter 且体积达到数百 MB，会被技能加载器整篇读取，直接阻断后续打包、校验和使用。本轮按 skill-creator 的入口原则替换为「frontmatter + 路由说明」，逐版本历史继续留在 `references/` 的同版本文档、已发布插件 ZIP 与 AWR `CHANGELOG.md`。

## 被替换的原文证据（仅哈希与有界摘要，未复制全文）

- DRL installed/candidate SKILL.md: 700,545,631 bytes, SHA-256 `388f9639be7ed0051e40caaef2a00e21e6215ef869550b475df54ded6aafaf41`.
- DRL 1.6.221 ZIP member SKILL.md 与上述字节一致（ZIP 内 compress_size 246,160,276）。
- AWR installed SKILL.md: 61,528,925 bytes, SHA-256 `973b1a1fbfb83d4bbb3bf143c985f296e85a437341fa30fd1e50e83430b79d26`.
- AWR release-source SKILL.md: 123,057,830 bytes, SHA-256 `ea958c2a0a8cc6da34b70df54873db55b8156c17b4873393619e5f3daf54c1fd`.

替换只改入口文件本身；脚本、参考文档、回执、资产和版本记录不因此删除或改写。新入口不声称旧日志内容已被逐条迁移到某一份文件；完整历史以原 ZIP 和既有版本文档为准。
