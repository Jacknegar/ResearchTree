<div align="center">

<img src="docs/images/yanji.svg" width="64" alt="研迹标志">

# 研迹 · Yanji

**把实验路线、失败原因和代码进度放进一张能点开的研究树。**

一个离线 HTML　·　Python 标准库　·　无需模型、账号或常驻服务

[**下载交互 Demo**](https://github.com/Jacknegar/ResearchTree/raw/refs/heads/main/demo/index.html)　·　[**快速开始**](#快速开始)　·　[记录第一次实验](#记录第一次实验)　·　[下载源码 ZIP](https://github.com/Jacknegar/ResearchTree/archive/refs/heads/main.zip)

[![研迹实拍，搜索优化的两条实验路线在分词缓存与增量索引处汇合，右侧显示耗时和召回率](docs/images/route.png)](demo/index.html)

</div>

## 先看一次失败

为什么最后只缓存分词结果？在 [Demo](demo/index.html) 里点橙色的 **缓存热门查询**，再点报告下的 **只缓存分词结果**，最后进入 **合并索引与分词缓存**。

| 这次尝试 | P95 延迟 | 接下来的决定 |
| --- | ---: | --- |
| 基线 | 1000 ms | 把索引和缓存分开测 |
| 缓存整页 | 1150 ms | 保留负结果，缩小缓存范围 |
| 只缓存分词 | 820 ms | 与增量索引合并 |
| 两条路线汇合 | 520 ms | 预热后召回率不变，冷启动还要复测 |

这是[公开示例](examples/search)中的虚构实验。上图和下图都是研迹实际运行的浏览器截图。Demo 另含一个为演示创建的 Git 仓库快照，可以查看 6 条提交、一次合并和 4 个未提交的文件。

[下载单文件 Demo](https://github.com/Jacknegar/ResearchTree/raw/refs/heads/main/demo/index.html) 后用浏览器打开。若看到 HTML 源码，请另存为 `yanji.html`，或解压源码 ZIP 后双击 `demo/index.html`。只看 Demo 无需 Python。

<details>
<summary><b>展开实拍 · 为什么缓存反而变慢了？</b></summary>

![负结果报告，显示延迟上升、待验证的解释和后续修正](docs/images/negative.png)

</details>

<details>
<summary><b>展开实拍 · 两个 Git 分支如何合并？</b></summary>

![按真实父提交关系绘制的示例仓库历史](docs/images/history.png)

</details>

## 快速开始

生成自己的研究树需要 **Python 3.8+**。要看提交和未提交改动，还需要在本机安装 **Git**。无需运行 `pip install`。

### Windows

1. [下载源码 ZIP](https://github.com/Jacknegar/ResearchTree/archive/refs/heads/main.zip) 并解压。
2. 双击 [Choose-Project.cmd](Choose-Project.cmd) 选择自己的项目根目录，或把项目文件夹拖到 [Open-Yanji.cmd](Open-Yanji.cmd) 上。
3. 浏览器会打开生成的 HTML。以后再运行一次就能更新。

### macOS、Linux 或终端

在终端里执行下面的命令。最后一行换成自己的项目根目录。Windows 上可将 `python3` 换成 `python`。

```sh
git clone https://github.com/Jacknegar/ResearchTree.git
cd ResearchTree
python3 -B scripts/launch.py examples/search
python3 -B scripts/launch.py "/path/to/your-project"
```

默认写入研迹目录下的 `dist/`，终端会打印文件位置。只读查看无需在目标项目安装任何东西。想固定输出路径或在服务器生成，可以运行下面这条命令，再把 HTML 拷到本地打开。

```sh
python3 -B scripts/launch.py "/path/to/your-project" --out dist/my-project.html --no-open
```

| 打开后看哪里 | 数据从哪里来 |
| --- | --- |
| **Git 历史** | 普通仓库可直接查看。按本地父提交绘制最近 200 条以内的记录，包含分叉和合并。上游进度依据本地引用，研迹不会执行 `git fetch`。 |
| **工作区** | 来自 `git status`。筛选文件路径，查看已暂存、未暂存、未跟踪和冲突。 |
| **研究路线** | 读取项目中的研究节点和报告。点节点查指标、原因、后续决定和证据提示。没有 Git 也能查看研究记录。 |

研迹只在生成时读取本地文件。浏览器刷新会重读这份快照。**Git 能告诉你改了什么，实验结论和分支关系要由项目记录提供。** 研迹不会从提交标题猜测研究动机，也不会读取 AI 聊天记录。

## 记录第一次实验

可以先在空目录试一遍。在研迹源码目录中运行下列命令，把 `../my-study` 换成你的**已有**实验目录。前两条命令会在目标目录的 `.research-tree/nodes/` 下创建两份可编辑的 Markdown，请把示例数值换成实测值。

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

## 分享前检查

生成的 HTML 自带数据，可能包含本地文件名、分支名、提交标题、实验指标和报告内容。先检查再分享。只想公开示例时，直接使用仓库里的 `demo/index.html`。请将自己的报告、项目元数据和生成目录按需加入目标项目的 `.gitignore`。

页面配色参考 [Stringers · Lime Runway](https://stringers.io/styles/cards/lime-runway.md)，README 的展示方式参考 [Stringers](https://github.com/komako-workshop/stringers)。
