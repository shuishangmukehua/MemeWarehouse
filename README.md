# MemeWarehouse · 梗百科

一个给 Codex 用的中文网络梗查询 skill。用本地词库查询梗、黑话与缩写的释义、出处和用法，减少凭空猜测。

从 [thawline/dsh-memewiki](https://github.com/thawline/dsh-memewiki) 适配而来，使用 Python 标准库查询 SQLite，不需要 DeepSeek Harness、Node.js、API Key 或第三方 Python 包。

## 能做什么

- 查标题、别名和拼音/英文 slug，也能从“这是什么梗”一类问句提取词条。
- 可选正文检索，默认只返回少量命中，控制上下文大小。
- 首次初始化后完全离线查询，查询内容不会发送到网络。
- 使用上游固定快照，共 **6,792 条**；词库构建时间为 **2026-11-05**，不是实时词库。

这是 Codex skill 适配版。上游 DSH 的设置页、请求前注入、在线投稿和词库同步功能未迁移。

## 安装与初始化

需要 Python 3.9 或更新版本，以及 Git。将仓库克隆到个人 skills 目录，文件夹命名为 `memewiki`：

**Windows PowerShell**

```powershell
git clone https://github.com/shuishangmukehua/MemeWarehouse.git "$HOME/.agents/skills/memewiki"
python "$HOME/.agents/skills/memewiki/scripts/download_database.py"
```

**macOS / Linux**

```bash
git clone https://github.com/shuishangmukehua/MemeWarehouse.git "$HOME/.agents/skills/memewiki"
python3 "$HOME/.agents/skills/memewiki/scripts/download_database.py"
```

如果你使用其他自定义技能目录，将命令中的目标路径替换为该目录。已有同名 skill 时不要覆盖其本地词库；先保留旧目录或换一个安装位置。

公开仓库不附带数据库。初始化命令从上游 GitHub 的固定提交下载约 17 MB 的词库，校验 SHA-256、表结构和条目数，成功后再保存；已有文件不会被覆盖。

若本机已有同一上游快照，也可以离线导入：

```text
python scripts/download_database.py --source-file "/path/to/memes.db"
```

Windows 如果 `python` 打开应用商店，请改用已安装的 Python 3 的完整路径，或已配置好的 `py -3`。下载脚本与查询脚本都只使用 Python 标准库。

## 使用

在 Codex 中输入：

> 用 $memewiki 查一下“去码头整点薯条”是什么梗，解释出处和用法。

也可以从仓库根目录直接执行：

```bash
python scripts/search_memes.py "去码头整点薯条是什么梗"
python scripts/search_memes.py "yyds" --limit 3
python scripts/search_memes.py "抽象" --full-text --limit 3
python scripts/search_memes.py "去码头整点薯条" --exact --max-chars 3000
python scripts/search_memes.py --stats
```

输出为 JSON。默认最多 3 条结果，每个正文字段最多 1,000 字；`truncated_fields` 标明截断字段。`--limit` 上限为 10，`--max-chars` 上限为 10,000。正文检索只有显式加 `--full-text` 才开启。

查不到只代表本地词库没有命中。社区资料可能有误，重要出处仍需查证；本项目不保证收录最新梗。

## 许可与致谢

**本仓库的代码与 skill 文档使用 [MIT](LICENSE) 许可。第三方词库不包含在这一授权中。**

- 上游项目：[thawline/dsh-memewiki](https://github.com/thawline/dsh-memewiki)，上游 MIT 文本见 [references/upstream-LICENSE](references/upstream-LICENSE)。
- 数据来源：上游分发的 cnmeme.wiki 词库。数据版权归相应权利方；本仓库不分发词库，也不为它重新授权。
- 原始致谢见 [NOTICE](NOTICE)，固定提交、快照哈希与适配范围见 [references/provenance.md](references/provenance.md)。

## 验证

不需要下载词库即可运行标准库测试：

```bash
python -m unittest discover -s tests -v
```
