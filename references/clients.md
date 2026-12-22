# 在当前项目使用研迹

如果只想打开研究树，运行 `yanji .` 或双击便携包中的 `Yanji.cmd` 即可。需要在助手里点名调用时，再按下面步骤配置。

## 1. 先确认运行位置

打开助手实际工作的项目根目录。远程 SSH、容器、WSL 与本地 Windows 可能使用不同文件系统和 PATH。请在执行命令的一侧安装[研迹命令行](../README.md#cli)，再试一次。

```sh
yanji --version
yanji . --json
```

成功时可看到 `path`、`nodes`、`warnings`、`commits`、`changes` 和 `git_error`。打开 `path` 对应的 HTML。若 `git_error` 非空，请检查是否装了 Git、是否选中仓库根目录。没有研究节点时，先看已有的 Git 和工作区信息。

**Windows 便携版**可直接双击 `Connect.cmd` 选择目标项目，无需把 `yanji` 加入 PATH。请保留完整解压目录。迁移到其他机器时重新检查技能文件里的路径，不要将个人目录路径提交到公开仓库。

## 2. 按需写入项目技能

```sh
yanji . --setup all
yanji . --check all
```

也可以将两处 `all` 同时换为 `codex,claude` 或一个客户端名。`--check` 用于检查落盘配置，不能验证客户端授权和模型调用。运行前请阅读已有同名文件。研迹不会覆盖内容不同的文件，遇到冲突请保留旧版并比较指令。

| 名称 | 项目中的技能文件 | 如何确认已识别 |
| --- | --- | --- |
| `codex` | `.agents/skills/yanji/SKILL.md` | 在 [Codex CLI 或 IDE 扩展](https://developers.openai.com/codex/skills/) 输入 `/skills` 或 `$`，选择 `yanji`。 |
| `claude` | `.claude/skills/yanji/SKILL.md` | 在 [Claude Code](https://code.claude.com/docs/en/skills) 的新会话输入 `/yanji`。 |
| `antigravity` | `.agents/skills/yanji/SKILL.md` | 在 [Antigravity IDE](https://antigravity.google/docs/skills/?tab=ide) 侧栏的 Customizations 检查技能。App 可输入 `/yanji`。 |
| `agy` | `.agents/skills/yanji/SKILL.md` | 在 [Antigravity CLI](https://antigravity.google/docs/skills/) 交互界面运行 `/skills reload`，再输入 `/yanji`。 |
| `dsh` | `.agents/skills/yanji/SKILL.md` | 在 [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/client/ui-skill/README.md) 的交互界面输入 `/` 查找 `yanji`，或输入 `/yanji`。 |

四个客户端共享 `.agents/skills` 下的同一份说明。只配置其中一个时，其他读取该目录的客户端也可能发现它。移除前请考虑共享范围，不要删除整个技能目录。DSH 同时发现同名技能时，请检查[查找优先级](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/skill/skill-filesystem/README.md)及 `.dsh/skills/yanji/`。如刚新增的技能没有出现，重新打开项目会话。

## 3. 做一次真实验收

在客户端选中 `yanji` 后，输入下面这句话。

> 为当前项目生成一次本地研究树。只返回报告路径、节点数和警告数。如果当前目录不对或 Git 不可用，请明确说明。

1. 查看客户端准备执行的命令，核对项目路径与权限。
2. 确认命令返回了文件路径，并在执行环境中打开该 HTML。用 `git status` 核对工作区，确认已记录的负结果和证据变更提示仍在。
3. 下次需要新进度时再运行一次。已有的 HTML 是静态快照。报告在本地生成，不需要模型推理。助手读取技能和回复时仍可能消耗自身额度。

### 怎样判断这一次真的生成了报告

**先记下旧报告的时间，再发出请求。** 同一个项目可能重复使用同一个输出路径。请核对客户端的工具执行结果、返回的 `path` 和文件更新时间。打开报告后，用 `git rev-parse HEAD` 对照当前版本。不要仅凭技能列表、进程退出码或一个已经存在的文件判定成功。

在 Windows 上以研迹仓库自身测试 v0.2.0 的便携版，得到以下结果。表中只记录实际调用到达的步骤。

| 客户端 | 本次结果 |
| --- | --- |
| Codex | 实际执行生成命令，返回路径对应本次新生成的 HTML。 |
| Antigravity CLI（`agy`） | 首次被命令权限拦截。仅对本次会话放行已核对的生成命令后，实际生成了 HTML。 |
| Antigravity 桌面端 | 尚未完成调用。CLI 的结果不能代替桌面端验收。 |
| Claude Code | 客户端提示未登录，未生成报告。 |
| DeepSeek Harness（`dsh`） | 无界面模式返回 `MISSING_CREDENTIAL`，未生成报告。请检查当前执行环境所选模型能否使用凭据。 |

两份成功生成的报告均保留了已记录的负结果和证据版本变化提示。项目内容、报告和客户端日志均未随本次验证公开。

### agy 显示成功却没有新文件

实测中，`agy --print` 无法弹出命令确认框时，生成命令被拒绝，但进程退出码仍为 0。若响应中的 `denied_actions` 包含 `command`，请先回到交互会话，确认工作目录和生成命令后再运行 `/yanji`。

无界面调用可通过 `--settings` 为本次会话提供精确的 `permissions.allow` 规则。Windows 下应核对整条命令，包括程序路径、引号和参数。便携版以本机技能文件中的实际路径为准。不要把本机路径提交到仓库，也不要为此放行所有命令。参阅 [Antigravity 权限说明](https://antigravity.google/docs/permissions/)。

<a id="hermes"></a>

## Hermes Agent

Hermes 使用独立的 [Skills Hub](https://hermesagent.com/docs/user-guide/features/skills)，不包含在 `--setup all` 中。在 Hermes 的终端环境中安装研迹命令行，再执行以下命令。

```sh
hermes skills install Jacknegar/ResearchTree/skills/yanji
hermes skills list
```

若仓库路径解析超时，可改用同一份 [SKILL.md](../skills/yanji/SKILL.md) 的直接地址。

```sh
hermes skills install https://raw.githubusercontent.com/Jacknegar/ResearchTree/main/skills/yanji/SKILL.md
```

审核安装来源，确认列表中出现已启用的 `yanji`，然后在会话中输入 `/yanji 为当前项目生成本地研究树`。远端报告留在远端。只把检查过的 HTML 传回自己的设备。

[返回快速开始](../README.md#quick-start)
