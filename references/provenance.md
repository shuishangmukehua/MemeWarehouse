# 来源与适配范围

- 上游项目：https://github.com/thawline/dsh-memewiki
- 作者：thawline；上游版本：0.1.20。
- 固定提交：588ec315a3c231e38e59ee00a79316d8eea2b3cb。
- 适配日期：2026-12-02。
- 本仓库不分发数据库。初始化脚本按需从上游固定提交下载 `data/memes.db`，6792 条；数据库元数据中的构建时间为 `2026-11-05 12:48:06`，来源为 `cnmeme.wiki /api/v1/public/memes`。
- 固定快照 SHA-256：`747f11f45a6d2b3dabd591932594c18d5f872ce85129d4c6fc8a3f9d106f0e48`。
- Python 查询器为本次 Codex 适配新增，使用只读 SQLite；不依赖上游 DSH/Node 运行时代码。
- 适配保留离线查询，包括标题、别名、slug、问句匹配和显式正文检索；没有迁移 DSH 设置页、请求前注入、词条编辑、在线同步与反馈投稿。

本仓库的 Codex 适配代码按根目录 `LICENSE` 中的 MIT 许可提供。上游 MIT 完整许可保留在 `references/upstream-LICENSE`，原始致谢保留在 `NOTICE`。

上游将数据库的数据版权单独归于原项目与 cnmeme.wiki，没有明确为数据授予 MIT。本仓库不把代码的 MIT 许可扩展到数据，也不对数据主张版权。下载器仅帮助用户从原始上游获取公开文件，不构成数据的再授权或使用保证。如需重新分发数据或用于有额外授权要求的用途，应向相应权利方确认。
