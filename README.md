<div align="center">

<img src="docs/images/yanji.svg" width="64" alt="研迹标志">

# 研迹 · Yanji

**把实验路线、失败原因和代码进度放进一张能点开的研究树。**

### [▶ 在线体验，不用下载](https://jacknegar.github.io/ResearchTree/)

[Windows 免安装版](https://github.com/Jacknegar/ResearchTree/releases/latest/download/Yanji-Windows-x64.zip) · [命令行](#cli) · [接入 AI](#clients) · [源码](https://github.com/Jacknegar/ResearchTree/archive/refs/heads/main.zip)

<a href="https://jacknegar.github.io/ResearchTree/"><img src="docs/images/route.png" alt="点击在线体验研迹。两条实验路线在增量索引与分词缓存处汇合，右侧是耗时和召回率。"></a>

</div>

**为什么放弃了整页缓存？** 从 [看负结果](https://jacknegar.github.io/ResearchTree/#failure) 开始，再点「看修正」和「看合并」。P95 延迟从 1150 ms 降到 820 ms，合并后是 520 ms。冷启动还没测，结论只适用于预热后的查询。

Demo 是[虚构实验](examples/search)，含 8 个研究节点、6 条示例提交和 4 个工作区变更。无需登录或上传代码。想离线观看，可解压源码 ZIP 后打开 `demo/index.html`。

<a id="quick-start"></a>

## 快速开始

选一种方式，打开自己的项目根目录。研迹每次生成一份独立 HTML 后就退出。报告可离线阅读，重新运行才会更新。生成过程不调用模型，也不需要后台服务。

### Windows x64

1. [下载 Windows 免安装版](https://github.com/Jacknegar/ResearchTree/releases/latest/download/Yanji-Windows-x64.zip)，完整解压。包里已带 Python。
2. 双击 **Yanji.cmd** 选择项目文件夹，或把文件夹拖到它上面。
3. 浏览器会打开研究树。生成的 HTML 在解压目录的 `dist/` 下。

需要接入编程助手时，再双击 **Connect.cmd** 选择项目。仅看报告可跳过这一步。[发行说明及 SHA-256 校验值](https://github.com/Jacknegar/ResearchTree/releases/latest)

<a id="cli"></a>

### 命令行 · macOS、Linux 和 Windows

已有 [uv](https://docs.astral.sh/uv/) 时，在项目根目录运行下面一行即可试用。`.` 表示当前目录，也可以换成带引号的绝对路径。

```sh
uvx --from https://github.com/Jacknegar/ResearchTree/releases/download/v0.2.0/yanji_tree-0.2.0-py3-none-any.whl yanji .
```

经常使用或需要接入助手时，安装一次即可。已有旧版，可在 `uv tool install` 后加 `--upgrade`。

```sh
uv tool install https://github.com/Jacknegar/ResearchTree/releases/download/v0.2.0/yanji_tree-0.2.0-py3-none-any.whl
yanji .
```

| 想做什么 | 运行 |
| --- | --- |
| 打开别处的项目 | `yanji "/path/to/my study"` |
| 指定输出位置，不启动浏览器 | `yanji . --no-open --out report.html` |
| 只返回报告路径、计数和 Git 状态 | `yanji . --json` |

命令行安装版默认把报告放在用户缓存目录，终端会打印完整路径。找不到命令时，运行 `uv tool update-shell` 并重新打开终端。用 `uv tool uninstall yanji-tree` 卸载，已生成的报告会保留。

<details>
<summary><b>已有 Python？也可以直接运行源码</b></summary>

使用 Python 3.8+ 标准库。下载源码 ZIP 解压或克隆仓库。Windows 上可将 `python3` 换成 `python`。

```sh
git clone https://github.com/Jacknegar/ResearchTree.git
cd ResearchTree
python3 -B scripts/launch.py examples/search
python3 -B scripts/launch.py "/path/to/your-project"
```

源码版报告默认写入研迹的 `dist/`，可指定 `--out` 和 `--no-open`。Windows 上也可双击 `Choose-Project.cmd`。

</details>

<a id="clients"></a>

## 接入 AI 助手

使用 Hermes 时请直接看 [Hermes Agent](#hermes)。下表中的五个客户端可双击 Windows 便携版的 **Connect.cmd**，或安装 `yanji` 后在**要查看的项目根目录**运行下面两条命令。

```sh
yanji . --setup all
yanji . --check all
```

`all` 覆盖下表五个入口。只用一部分时，可把两行的 `all` 都换成单个名称或逗号列表，例如 `codex,claude`。

| 客户端 | 名称 | 在项目会话中尝试 |
| --- | --- | --- |
| Codex | `codex` | `$yanji 生成当前项目的研究树` |
| Claude Code | `claude` | `/yanji 生成本地报告` |
| Antigravity IDE / App | `antigravity` | 输入「用 yanji 生成研究树」，App 也能用 `/yanji` |
| Antigravity CLI | `agy` | `/skills reload` 后输入 `/yanji` |
| DeepSeek Harness | `dsh` | 在交互界面输入 `/yanji` |

五个入口共用两份项目内的 `SKILL.md`。配置不会启用钩子、修改全局设置或覆盖不同内容的同名文件。`--check` 核对本地配置。要确认客户端实际识别并运行成功，请在新会话里调用一次，再打开它返回的 HTML。通过 AI 客户端对话时，客户端自身仍可能使用模型额度。

[按客户端检查、处理同名冲突和迁移项目 →](references/clients.md)

<a id="hermes"></a>

### Hermes Agent

Hermes 通过自己的 Skills Hub 安装。在 Hermes 的执行环境里先确认 `yanji --version` 可用，再执行以下命令，按提示审核来源。

```sh
hermes skills install Jacknegar/ResearchTree/skills/yanji
hermes skills list
```

在对话中输入 `/yanji 为当前项目生成研究树，只返回 HTML 路径和摘要计数`。远端或容器里的报告会留在执行环境中。[Hermes 备用安装方式](references/clients.md#hermes) · [查看 Skill](skills/yanji/SKILL.md)

## 看懂一张研究树

| 视图 | 可以核对什么 |
| --- | --- |
| **研究路线** | 研究节点和报告中的问题、指标、结论、失败原因与下一步。连线来自已记录的前驱关系。 |
| **Git 历史** | 本地可见的最近 200 条以内的提交及父子关系。上游进度依据本地引用，研迹不执行 `git fetch`。 |
| **工作区** | `git status` 中的已暂存、未暂存、未跟踪和冲突文件，可按路径筛选。 |

普通 Git 仓库可以直接看版本与文件变化。研究路线和实验结论需要有对应记录，研迹不会从提交标题推测动机。未安装 Git 时仍可阅读已有研究节点。

<details>
<summary><b>查看实际截图 · 失败报告和 Git 分支</b></summary>

![负结果报告，显示延迟上升、待验证的解释和后续修正](docs/images/negative.png)

![两个分支按父提交关系汇合](docs/images/history.png)

</details>

## 记录第一次实验

这一步可选。请在[研迹源码](https://github.com/Jacknegar/ResearchTree/archive/refs/heads/main.zip)解压后的根目录运行下列命令，把 `../my-study` 换成自己的**已有**实验目录。前两条命令在目标项目的 `.research-tree/nodes/` 下各创建一份可编辑的 Markdown。请用实测值替换示例数字。

```sh
python3 -B scripts/research_tree.py --repo "../my-study" add --id baseline --title "建立基线" --status completed --observation "预热后 P95 为 1000 ms"
python3 -B scripts/research_tree.py --repo "../my-study" add --id cache --title "尝试整页缓存" --link branches:baseline --status completed --outcome negative --observation "P95 升至 1150 ms" --reason "缓存淘汰的开销还未单独测量" --decision "下一步只缓存分词结果"
python3 -B scripts/launch.py "../my-study"
```

`completed` 表示实验执行完成，`negative` 表示结果没有支持预期。点 **失败与负结果** 可以找到它。示例只有文字记录，页面会提示缺少独立证据。可用 `--source results/summary.json` 关联项目内的实测文件，用 `--link revises:cache` 在新节点记录一次修正。

[Markdown 节点示例](examples/search/.research-tree/nodes/03-cache.md) · [项目配置](examples/search/.research-tree/project.json) · [记录格式](references/records.md) · [完整阅读器](references/visual.md) · [重新生成公开 Demo](examples/build_demo.py)

## 分享前检查

HTML 自带数据，可能包含本地路径、提交标题、实验指标和报告内容。浏览前无需联网，公开前请检查全部内容和附件。使用便携版时还请检查生成的技能文件中是否含本机路径。只想演示产品时，直接分享[公开 Demo](https://jacknegar.github.io/ResearchTree/)。

页面配色参考 [Stringers · Lime Runway](https://stringers.io/styles/cards/lime-runway.md)，README 的展示方式参考 [Stringers](https://github.com/komako-workshop/stringers)。
