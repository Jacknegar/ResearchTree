<div align="center">

<img src="docs/images/yanji.svg" width="64" alt="研迹标志">

# 研迹 · Yanji

**把实验路线、失败原因和代码进度放进一张能点开的研究树。**

### [▶ 在线体验，不用下载](https://jacknegar.github.io/ResearchTree/)

[Windows 免安装版](https://github.com/Jacknegar/ResearchTree/releases/latest/download/Yanji-Windows-x64.zip) · [命令行](#cli) · [Hermes](#hermes) · [源码](https://github.com/Jacknegar/ResearchTree/archive/refs/heads/main.zip)

<a href="https://jacknegar.github.io/ResearchTree/"><img src="docs/images/route.png" alt="点击在线体验研迹。两条实验路线在增量索引与分词缓存处汇合，右侧是耗时和召回率。"></a>

</div>

**为什么放弃了整页缓存？**　点 [看负结果](https://jacknegar.github.io/ResearchTree/#failure)，再点「看修正」和「看合并」。P95 从 1150 ms 降到 820 ms，合并后是 520 ms。冷启动还没测，结论只适用于预热后的查询。

在线 Demo 使用[虚构实验](examples/search)，含 8 个研究节点、6 条示例提交和 4 个工作区变更。无需登录或上传代码。想离线体验，解压源码 ZIP 后打开 `demo/index.html`。

<a id="quick-start"></a>

## 快速开始

### Windows x64

1. [下载便携包](https://github.com/Jacknegar/ResearchTree/releases/latest/download/Yanji-Windows-x64.zip) 并完整解压。包内已带 Python。
2. 双击 **Yanji.cmd** 选择自己的项目根目录，也可以把文件夹拖到它上面。
3. 浏览器打开报告，文件在解压目录的 `dist/`。下次重新运行即可更新。

本机装有 Git 才能读取提交与工作区。没有 Git 时仍能查看研究记录。[发行说明及 SHA-256 校验值](https://github.com/Jacknegar/ResearchTree/releases/latest)

<a id="cli"></a>

### 命令行 · macOS、Linux 和 Windows

已有 [uv](https://docs.astral.sh/uv/) 时，在项目根目录执行下面一行即可试用。末尾的 `.` 表示当前项目，也可以替换为带引号的目录路径。

```sh
uvx --from https://github.com/Jacknegar/ResearchTree/releases/download/v0.1.0/yanji_tree-0.1.0-py3-none-any.whl yanji .
```

经常使用可以安装 `yanji`。下载后本地生成报告，无需模型和后台服务。

```sh
uv tool install https://github.com/Jacknegar/ResearchTree/releases/download/v0.1.0/yanji_tree-0.1.0-py3-none-any.whl
yanji .
```

- 只生成文件时运行 `yanji . --no-open --out report.html`。默认位置是系统用户缓存，终端会打印路径。明确指定的文件可能被 Git 跟踪，分享前请检查。
- `yanji . --json` 只打印本机路径、数量和 Git 状态，不打开浏览器。
- 命令找不到时，先运行 `uv tool update-shell` 再重新打开终端。用 `uv tool uninstall yanji-tree` 卸载，已生成的报告会保留。

<a id="hermes"></a>

### Hermes Agent

在运行 Hermes 的同一台机器或容器中，先按上节安装 `yanji`，确认 `yanji --version` 可用。然后安装 [研迹 Skill](skills/yanji/SKILL.md)，按客户端提示审核来源。

```sh
hermes skills install Jacknegar/ResearchTree/skills/yanji
hermes skills list
```

若仓库路径解析超时，也可以用同一个文件的直接地址安装。两种方式选一种即可。

```sh
hermes skills install https://raw.githubusercontent.com/Jacknegar/ResearchTree/main/skills/yanji/SKILL.md
```

在 Hermes 对话里输入下面这句话。项目目录需要在 Hermes 所用的终端环境中可访问。

> /yanji 为当前项目生成研究树。给我 HTML 路径、研究节点数和待核对项数量。

Skill 调用 `yanji . --json`，不读取对话历史。报告保存在执行命令的机器上。远端运行时，需将 HTML 拷回自己的电脑打开。[Hermes 官方 Skill 指南](https://hermesagent.com/docs/user-guide/features/skills)

<details>
<summary><b>已有 Python？直接运行源码</b></summary>

Python 3.8+ 标准库即可。下载源码 ZIP 解压或克隆仓库。Windows 上可用 `python` 代替 `python3`。

```sh
git clone https://github.com/Jacknegar/ResearchTree.git
cd ResearchTree
python3 -B scripts/launch.py examples/search
python3 -B scripts/launch.py "/path/to/your-project"
```

源码版报告默认写入研迹的 `dist/`，可指定 `--out` 和 `--no-open`。Windows 上也可双击 `Choose-Project.cmd`。

</details>

## 看懂一张研究树

| 打开后看哪里 | 数据从哪里来 |
| --- | --- |
| **Git 历史** | 普通仓库可直接查看。按本地父提交绘制最近 200 条以内的记录，包含分叉和合并。上游进度依据本地引用，研迹不会执行 `git fetch`。 |
| **工作区** | 来自 `git status`。筛选文件路径，查看已暂存、未暂存、未跟踪和冲突。 |
| **研究路线** | 读取项目中的研究节点和报告。点节点查指标、原因、后续决定和证据提示。没有 Git 也能查看研究记录。 |

研迹只在生成时读取本地文件。浏览器刷新会重读这份快照。**Git 能告诉你改了什么，实验结论和分支关系要由项目记录提供。** 研迹不会从提交标题猜测研究动机，也不会读取 AI 聊天记录。

## 记录第一次实验

这一步可选。请在[研迹源码](https://github.com/Jacknegar/ResearchTree/archive/refs/heads/main.zip)解压后的根目录运行下列命令，把 `../my-study` 换成你的**已有**实验目录。前两条命令会在目标目录的 `.research-tree/nodes/` 下创建两份可编辑的 Markdown，请把示例数值换成实测值。

```sh
python3 -B scripts/research_tree.py --repo "../my-study" add --id baseline --title "建立基线" --status completed --observation "预热后 P95 为 1000 ms"
python3 -B scripts/research_tree.py --repo "../my-study" add --id cache --title "尝试整页缓存" --link branches:baseline --status completed --outcome negative --observation "P95 升至 1150 ms" --reason "缓存淘汰的开销还未单独测量" --decision "下一步只缓存分词结果"
python3 -B scripts/launch.py "../my-study"
```

实验跑完也可能得到负结果。这里的 `completed` 表示执行完成，`negative` 表示结果没有支持预期。点 **失败与负结果** 就能找到它。

这个最小示例只有文字记录，页面会提示缺少独立证据。有实测文件时，可在创建节点的命令末尾加 `--source results/summary.json`，路径相对项目根目录。要记录一次修正，用 `--link revises:cache`。合并路线时可重复写 `--link merges:节点ID`。

也可以参考 [Markdown 节点](examples/search/.research-tree/nodes/03-cache.md) 和 [项目配置](examples/search/.research-tree/project.json) 直接编辑文件。在配置中设置 `focus` 指定默认节点，设置 `"discover": false` 关闭自动发现材料。详见[记录格式](references/records.md)。

### 交给 AI 助手

把下面这段发给能访问两个目录的编程助手，替换两处路径即可。

> 请从「研迹源码目录」运行 `python -B scripts/launch.py "我的项目根目录" --no-open`。返回生成的 HTML 路径。只读项目，保留报告里的负结果和未验证项。如果缺少研究记录，请说明缺少什么，不要根据代码猜实验结论。

[可选 Skill 安装](references/install.md) · [完整阅读器](references/visual.md) · [重新生成公开 Demo](examples/build_demo.py)

<details>
<summary><b>查看实际截图 · 失败报告和 Git 分支</b></summary>

![失败节点的延迟、待验证的解释和后续修正](docs/images/negative.png)

![两个分支按父提交关系汇合](docs/images/history.png)

</details>

## 分享前检查

生成的 HTML 自带数据，可能包含本地文件名、分支名、提交标题、实验指标和报告内容。先检查再分享。只想公开示例时，直接使用仓库里的 `demo/index.html`。请将自己的报告、项目元数据和生成目录按需加入目标项目的 `.gitignore`。

页面配色参考 [Stringers · Lime Runway](https://stringers.io/styles/cards/lime-runway.md)，README 的展示方式参考 [Stringers](https://github.com/komako-workshop/stringers)。
