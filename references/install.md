# 安装与移植

解压 `yanji.zip`，将得到的 `yanji` 文件夹放到下表对应的技能目录。以 Codex 的用户级安装为例，最终路径应为 `~/.agents/skills/yanji/SKILL.md`。打开新对话后输入 `$yanji 接手当前目录`。旧版单文件安装仅保留原有能力。更新前备份旧目录，安装脚本不会替换不同的版本。

| 客户端 | 当前用户 | 仓库级 |
|---|---|---|
| Codex | `~/.agents/skills/yanji` | `.agents/skills/yanji` |
| Claude Code | `~/.claude/skills/yanji` | `.claude/skills/yanji` |
| Gemini CLI | `~/.agents/skills/yanji` | `.agents/skills/yanji` |
| Google Antigravity | `~/.gemini/config/skills/yanji` | `.agents/skills/yanji` |

打开新对话，说“用研迹接手当前目录，给我研究主线、未解决的问题和经验”。Codex 也可使用 `$yanji`，Claude Code 可使用 `/yanji`。Gemini CLI 与 Antigravity 可直接用自然语言点名技能。定时刷新使用选定的 Python 环境，浏览器可直接打开生成的 HTML。

## 从源码安装或打包

在 `ResearchTree` 源码目录运行 `python3 scripts/install.py --package dist/yanji.zip` 即可生成独立安装包。已有同名 ZIP 时使用新的输出文件名。

源码用户可运行 `python3 scripts/install.py --user`，将客户端技能目录链接到这份源码，也可运行 `python3 scripts/install.py --project /path/to/project`，为单个项目复制技能。两种方式都会保留已有的不同版本。

目录依据见 [Codex 官方说明](https://developers.openai.com/codex/skills/)、[Claude Code 官方说明](https://code.claude.com/docs/en/skills)、[Gemini CLI 官方说明](https://geminicli.com/docs/cli/skills/) 和 [Antigravity 官方说明](https://antigravity.google/docs/skills)。

图的“总览 → 节点 → 证据”交互参考了 [Understand-Anything](https://github.com/Egonex-AI/Understand-Anything)。生成器、页面和数据格式为本技能独立实现。
