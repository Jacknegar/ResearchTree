# 安装与移植

将下载的 `ResearchTree/` 放在持久位置。进入该目录后运行一种安装方式。

```sh
python3 scripts/install.py --user
# 或随一个项目分发
python3 scripts/install.py --project /path/to/project
```

| 客户端 | 当前用户 | 仓库级 |
|---|---|---|
| Codex | `~/.agents/skills/yanji` | `.agents/skills/yanji` |
| Claude Code | `~/.claude/skills/yanji` | `.claude/skills/yanji` |
| Gemini CLI | `~/.agents/skills/yanji` | `.agents/skills/yanji` |
| Google Antigravity | `~/.gemini/config/skills/yanji` | `.agents/skills/yanji` |

用户安装将发现目录链接到同一份技能。仓库安装会把可分发的技能复制到 `.agents/skills`，再创建 Claude Code 的相对链接。Windows 无法创建符号链接时使用副本。重复安装相同内容是幂等操作，已有不同版本会报告冲突并保留原文件。

打开新对话，说“用研迹接手当前目录，给我研究主线、未解决的问题和经验”。Codex 也可使用 `$yanji`，Claude Code 可使用 `/yanji`。Gemini CLI 与 Antigravity 可直接用自然语言点名技能。定时刷新使用系统 Python，浏览器可直接打开生成的 HTML。

目录依据见 [Codex 官方说明](https://developers.openai.com/codex/skills/)、[Claude Code 官方说明](https://code.claude.com/docs/en/skills)、[Gemini CLI 官方说明](https://geminicli.com/docs/cli/skills/) 和 [Antigravity 官方说明](https://antigravity.google/docs/skills)。

图的“总览 → 节点 → 证据”交互参考了 [Understand-Anything](https://github.com/Egonex-AI/Understand-Anything)。生成器、页面和数据格式为本技能独立实现。
