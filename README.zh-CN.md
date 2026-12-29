<div align="center">

# Aladdone

**让 AI 助手替你在网页和 Mac 软件里填表、办重复的事，做得越多越省。**

[![许可证](https://img.shields.io/badge/license-Apache_2.0-blue)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.12_%7C_3.13-blue)](requirements.txt)
[![MCP](https://img.shields.io/badge/MCP-server-8A2BE2)](https://modelcontextprotocol.io)
![平台](https://img.shields.io/badge/platform-macOS_%7C_Windows_%7C_Linux-lightgrey)

[快速开始](#快速开始) · [工作原理](docs/how-it-works.zh-CN.md) · [实测](#实测) · [对比](#对比) · [English](README.md)

</div>

Aladdone 是一个 MCP 服务，让你正在用的 AI 助手（例如 Claude Code）替你完成重复工作：在网页和 Mac 软件里填表单、按步骤操作页面、测试网页应用。它记得事情怎么做，会从你的纠正中学习，遇到不能撤销的操作会先停下。

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/curve-zh-dark.svg"><img alt="连填十次，每张表用的 token：Aladdone 降到零，Playwright MCP 没有下降" src="docs/img/curve-zh-light.svg"></picture>

<sub>每张表有 9 到 22 个值，所以按值的个数平均。十张平均下来，Aladdone 每张 4,529 token，Playwright MCP 每张 691,736；两边用同一个模型、同样的数据，分别填对 30/30 和 29/30。后一个数字包含重复读入的上下文，服务器可以缓存。调用 Aladdone 的助手自己用的 token 不在这张图里，见[实测](#实测)。</sub>

## 能做什么

| 工作 | 你怎么说 | 你会得到什么 |
|---|---|---|
| **填表单** | “把新团队的采购申请填好，先别提交。” | 每个值都从页面读回核对，并列出还空着的栏位 |
| **在 Mac 软件里填写**（可选） | “把这家供应商填进库存软件打开的窗口里，保存前先问我。” | 每个值都从窗口读回核对，停在“保存”之前 |
| **按步骤操作页面** | “新建这张订单，告诉我订单号。” | 按了哪些按钮、页面现在显示什么 |
| **测试网页应用** | “新建一张 12 把椅子的加急订单，检查总价是不是 1683.00 欧元。” | 该出现的文字有没有出现；出错时分清是网页的问题，还是它自己填错 |

## 特点

- **边用边学。** 一栏填对两次，或者一件事用同样的步骤做成两次，以后就由程序重复，不调用模型，不花 token。
- **从纠正中学。** 说一句“送货要求填错栏了”，它就记住了。不用逐步审批，也不用先录制。
- **就在你现有的对话里用。** 助手掌握背景、查找数据，Aladdone 负责输入和点击。只要客户端支持 MCP，用什么模型都行。
- **用你自己的浏览器。** 在你的默认浏览器里单独开一个窗口做事，沿用你已有的登录，不碰其他标签页。填表期间不会往服务器存任何东西。
- **也能操作 Mac 软件。** 安装时加上 `--desktop`，它也能在浏览器以外的软件里填写和按按钮，底层用的是开源的 [Cua Driver](https://github.com/trycua/cua)。它读的是窗口里的控件，不会给你的屏幕截图。
- **也能用说的。** 说一句“这一页我来说，你来做”，就会打开一个小窗口听你说：每说一句马上做，再开口就能打断，做完以后说过和做过的事都会回到你的对话里。凡是会保存、发送、删除的按钮，按之前都会先出声问你。
- **逐栏核对。** 每一栏填完都读回来检查。
- **默认安全。** 提交、发送、付款、删除这类按钮，没有点名允许就不按。在 Mac 软件里更严：除了“下一步”“搜索”这类明显无害的按钮，按之前都会先问你。
- **记忆留在本机。** 只有三个能直接打开看的文本文件，存的是栏位名称和你说的规则，不存填进去的值。

![填写练习订单](docs/demo.gif)

<sub>4 秒填完一张练习表单，没有调用模型，停在“Create order”之前。</sub>

## 快速开始

需要 macOS、Windows 或 Linux、[Claude Code](https://claude.com/claude-code)，以及 Chrome 144 或更新版本。不用装 Python，也不用另外设置。

**1. 安装**

```bash
curl -fsSL https://github.com/callzhang/aladdone/releases/latest/download/install.sh | sh
```

在 Windows 上用 PowerShell：

```powershell
irm https://github.com/callzhang/aladdone/releases/latest/download/install.ps1 | iex
```

它会下载适合你系统的程序（25 到 53 MB，有进度条），并登记到 Claude Code。中途断了就再运行一次，会接着下载。更新也用这条命令。

如果还想让它操作 Mac 软件（macOS 14 或更新），加上 `--desktop`。这样会再下载 63 MB，把 Cua Driver 装进“应用程序”文件夹：

```bash
curl -fsSL https://github.com/callzhang/aladdone/releases/latest/download/install.sh | sh -s -- --desktop
```

**2. 试一下。** 重新启动 Claude Code，说：

> 用 aladdone 填一下练习表：Elmstead Labs，12 把 Office chair，2027 年 2 月 18 日送到，加急。先别提交。

**3. 允许它使用你的浏览器，只需一次。** 第一次用时 Chrome 还不让它连。在 macOS 上，它会替你打开那个开关所在的页面；在 Windows 和 Linux 上请自己打开 `chrome://inspect/#remote-debugging`。勾选“Allow remote debugging for this browser instance”，让助手继续，Chrome 询问时点“Allow”。macOS 可能还会问是否允许 Chrome 查找本地网络上的设备，Aladdone 用不到这个权限。

它会新开一个窗口，填好表，留在那里给你检查。练习表就在安装包里，只在你的电脑上运行。

每个新对话 Chrome 都会再问一次。**这个许可针对整个浏览器**；Aladdone 只用自己的窗口，但不用时请把它关掉。Aladdone 要和浏览器在同一台电脑上运行。

**4. 只有操作 Mac 软件才需要：打开一个开关，只需一次。** 打开一个带表单的软件，例如在“通讯录”里新建一张名片，然后说：

> 用 aladdone 填一下“通讯录”里打开的名片：Ada Elmstead，Leeds。先别保存。

macOS 会问是否允许“CuaDriver”控制这台电脑：点“打开系统设置”，在“辅助功能”里打开 CuaDriver，再让助手继续。不需要屏幕录制权限。**打开后，Cua Driver 可以操作你账户下的所有软件**；不用时请关掉。

填表不需要模型，在 Mac 软件里按按钮也不需要；按步骤操作网页和做测试需要，见[配置](#配置)。

<details>
<summary>其他 MCP 客户端、从源码运行、没有桌面的服务器</summary>

**从插件市场安装**，不运行脚本：`claude plugin install aladdone --marketplace callzhang/aladdone`。这样装，第一次启动 Claude Code 时会下载约 100 MB，而且不显示进度。

**Claude Desktop 等支持 MCP 安装包的客户端：** 从 [releases](https://github.com/callzhang/aladdone/releases) 下载 `aladdone.mcpb`。目前只在 Claude Code 里试过。

**从源码运行**，需要 Python 3.12 或更新版本：

```bash
git clone https://github.com/callzhang/aladdone.git && cd aladdone
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
claude mcp add --scope user aladdone -- "$PWD/.venv/bin/python" "$PWD/hand/server.py"
```

**Cua Driver** 是一个独立的软件，MIT 许可。你自己装过的话，安装程序不会动它；用 `--desktop` 装的，再运行同一条命令会一起更新，它向开发方发送使用统计的功能也已关掉。不想要了，删除 `/Applications/CuaDriver.app` 即可。

**在没有桌面的 Linux 服务器上**，或设了 `ALADDONE_BROWSER=private` 时，它会启动一个没有登录的全新浏览器。这种方式只能从源码运行，需要先安装：

```bash
sudo apt install xvfb openbox dbus at-spi2-core libglib2.0-bin python3-gi gir1.2-atspi-2.0 xclip xdotool libx11-6 libxtst6
```

</details>

## 使用

你不用自己调用工具，直接说要做什么，助手会选合适的工具。填一张表通常是这样：

| 步骤 | 你或助手做什么 | 工具 |
|---|---|---|
| 1 | 你说：“把 https://… 的采购申请替新团队填好，先别提交。” | |
| 2 | 助手查看表单要填什么，以及你以前对它的要求 | `look` |
| 3 | 助手从聊天和文件里找齐数据，按栏位名称交给 Aladdone 填 | `do` |
| 4 | 你说：“送货要求应该填在‘采购理由’里。”它改好并记住 | `do`，带 `corrects` |
| 5 | 你说：“以后备注里都写上供应商。”这条规则留到以后用 | `note` |
| 6 | 你检查表单。只有你同意，才会按“提交” | `do`，带 `allow` |

### 工具

| 工具 | 做什么 | 主要参数 |
|---|---|---|
| `look` | 打开表单，列出栏位、选项、必填项、当前内容、按钮（Mac 软件）和你以前说的规则；不填任何东西 | `url`；Mac 软件用 `app` |
| `do` | 完成一件事：填表、按步骤操作或做测试 | `goal` 目标，`values` 数据，`url` 网址；Mac 软件用 `app` 指定软件，`press` 指定要按的按钮；`expect` 应该出现的文字；`allow` 允许按的、不能撤销的按钮；`corrects` 表示这是你的纠正 |
| `talk` | 你说话，它操作打开的网页；在它的窗口里点“结束”为止 | `url`；`background` 对话里已经知道、有助于听懂你的信息 |
| `note` | 记下、替换或忘掉你说的规则 | `text`，`replaces` |
| `skills` | 列出学会的工作 | |
| `confirm` | 确认学会的做法是对的，或者忘掉它 | `skill`，`good` |
| `stop` | 停止正在做的事 | |
| `close` | 关掉 Aladdone 的窗口，没提交的内容也一起关掉；不调用它，窗口会留给你 | |

客户端会在工具名前加上服务的名字，例如在 Claude Code 里是 `mcp__aladdone__look`。

### 配置

填认得出名字的栏位不需要模型。其他操作（按步骤操作页面、做测试、填名字不清楚的栏位）要配一个看得懂图的模型，走 OpenAI 格式的接口；目前测过的是 vLLM 上的 Qwen3.8-27B。想用说话来操作，再填一个同一地址上的语音识别模型（`asr_model`，走 `/audio/transcriptions`），目前测过的是 Qwen3-ASR。安装时一起填上，装好以后再运行一次也可以（需要密钥就再加 `--config llm_key=…`）：

```bash
curl -fsSL https://github.com/callzhang/aladdone/releases/latest/download/install.sh | sh -s -- --config llm_url=http://my-server:8000/v1 --config llm_model=my-model
```

从源码运行时，设这些变量：

| 变量 | 含义 | 默认值 |
|---|---|---|
| `LLM_URL` | 接口地址 | `http://127.0.0.1:8900/v1` |
| `LLM_MODEL` | 模型名 | `qwen3.8-27b` |
| `LLM_API_KEY` | 密钥，不会写到磁盘 | |
| `ASR_MODEL` | 语音识别模型的名称；地址不同时另设 `ASR_URL` | |
| `ALADDONE_BROWSER` | `default`：你的默认浏览器；`private`：没有登录的全新浏览器（Linux）；也可以填另一个浏览器的用户数据文件夹 | `default`，没有桌面时是 `private` |
| `HAND_BOOK` | 记忆存放位置 | `~/.local/share/computer-use-hand/skills.json` |

## 工作原理

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/flow-zh-dark.svg"><img alt="Aladdone 的工作流程" src="docs/img/flow-zh-light.svg"></picture>

记忆按栏位存，不是整段录制，所以多几行、少几个值、栏位换了顺序都不受影响。页面改版时由模型接手，再学会新的填法。方法、实验和相关研究见 **[工作原理](docs/how-it-works.zh-CN.md)**。

## 实测

### 第一次和熟练以后

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/firsttry-zh-dark.svg"><img alt="一次填对：第 1 张 0/3，之后 27/27" src="docs/img/firsttry-zh-light.svg"></picture>

同一种表单，每次数据都不同，三组平均：

| | 第 1 张 | 第 4 到 10 张 | 同样是第 4 到 10 张，关掉记忆 |
|---|---|---|---|
| 填表用的 token | 15,529 | **1,858**，第 10 张为 0 | 18,374 |
| 一次填对，不用纠正 ¹ | 0 / 3 | **21 / 21** | 2 / 21 |
| 整段对话的 token ¹ | 36,543 | **24,179** | 38,281 |
| 整段对话的中位耗时 ¹ | 57 秒 | **43 秒** | 56 秒 |

<sub>¹ 数据要助手自己从文件里找，还有一条公司规矩只有用户知道，用户只说一次。</sub>

### 在 Claude Code 里和 Playwright MCP 同题比较

同一张采购表、同样的数据，各填 8 张，每张都是新对话：

| | Aladdone | Playwright MCP |
|---|---|---|
| 最后填对 | 8 / 8 | 8 / 8 |
| 一次填对，不用纠正 | **6 / 8** | 4 / 8 |
| 每张读入的 token | **140,426** | 605,029 |
| 每张费用 | **0.08 美元** | 0.28 美元 |
| 中位耗时 | **64 秒** | 88 秒 |

### 测试网页应用

一个练习用的办公网站，有记忆和没有记忆各做同样的 80 次；80 次里有 32 次预先埋了缺陷，每做十次，网站会在第六次之后改版：

| | 有记忆 | 关掉记忆 |
|---|---|---|
| 录入正确，并且找到缺陷或没有误报 | 80 / 80 | 80 / 80 |
| 每次的 token，十次平均 | **4,574** | 9,932 |
| 每次的 token，第 4 到 6 次 | **0** | 9,824 |
| 每次的 token，第 7、8 次，网站刚改版 | 8,385 | 10,484 |
| 中位耗时，第 1 次 | 9.3 秒 | 9.4 秒 |
| 中位耗时，第 4 到 6 次 | **4.2 秒** | 8.9 秒 |
| 中位耗时，第 7、8 次，网站刚改版 | 8.6 秒 | 8.9 秒 |
| 中位耗时，第 10 次 | 4.7 秒 | 8.5 秒 |

样本不多，表单和页面都是虚构的，测试时机器也很忙。Playwright MCP 是通用浏览器工具，能做的远不止填表。测试方法、原始记录和不利的结果见[工作原理](docs/how-it-works.zh-CN.md#4-实验)和[全部实验（英文）](docs/experiments.md)。

## 对比

| | 在现有对话里用 | 边用边学 | 从纠正中学 | 重复时不用模型 | 提交前停下 | 桌面程序 | 系统 |
|---|---|---|---|---|---|---|---|
| **Aladdone** | ✅ | ✅ 按栏位 | ✅ | ✅ | ✅ | macOS，通过 Cua Driver | macOS、Windows、Linux |
| Playwright MCP | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | 全部 |
| Munim | ✅ | – | – | ✅ 要先录制 | 按网站设置 | ✅ | 全部 |
| Cua Driver | ✅ | – | – | – | – | ✅ | 全部 |
| OpenSkydive（Mars） | ✅ | – | – | – | ✅ 任务接口 | ✅ | macOS、Windows |
| Shulu | ✅ | ❌ | – | ✅ 存好的流程 | 标记过的流程 | ❌ | macOS、Linux |
| Cohand | ✅ | – | – | – | 可打开 | ❌ | macOS、Linux |
| OpenAI Skydive | ❌ 独立会话 | – | – | – | ✅ | ✅ | macOS、Windows |

<sub>内容来自各项目自己的文档，查阅日期 2026 年 12 月 27 日。“–”表示文档里没找到。出处和更多项目见 [docs/comparison.md](docs/comparison.md)。</sub>

## 限制

- 网页：在 macOS 15（Apple 芯片和 Intel）、Linux、Windows Server 2022 和 2025 的 Chrome 上测过，还没在 Windows 10、11 的桌面上试过。同内核的其他浏览器没测过。在 Windows 上只能操作网页，不能操作软件。“实测”一节的数据都是在 Linux 上跑的。
- Mac 软件：在 macOS 15（Apple 芯片和 Intel）上用练习表和“通讯录”的栏位测过，还没有用业务软件测过。日期栏读不回来，留给你填。有些按钮从外部按不了，例如“通讯录”的“完成”。很多软件输入后立刻保存，所以“填表期间不保存”只对网页成立。它看到的是软件给栏位起的名字，有些不够清楚。
- 用你自己的浏览器时，看不到网页里嵌入的、来自其他网站的框架。网页弹出“确定删除吗？”这类问题时，一律回答“否”并告诉你。
- “填表期间不保存”是按请求的名称判断的，只管它自己的窗口，到这件事做完为止。通过 WebSocket 等其他通道保存的网页不在此列。
- 程序能确认值填进了哪一栏，不能确认值本身对不对。**提交前请看一眼。**
- “提交前停下”靠按钮上的中英文字判断。
- 说话操作：只用合成的英文语音在练习网站上测过，还没有真人、口音和嘈杂环境的测试。名字可能听错。每句话的录音会发给你设置的语音识别模型。
- 不是通用的电脑操控程序：60 个没见过的桌面任务做对 48%，其他程序里最好的是 72%（[详情](docs/experiments.md#results)）。

## 计划

- [x] 使用你自己的登录，填表期间不保存任何东西
- [x] 支持 macOS，做成不用另装东西的安装包
- [x] 可选支持 Mac 软件
- [x] 支持 Windows（网页）
- [x] 用说话操作网页
- [ ] 支持 Windows 软件
- [ ] 在真实的内部系统上试用

## 参与

欢迎提 issue 和 pull request；较大的改动请先开 issue。检查不需要模型：

```bash
cd hand && ../.venv/bin/python test_hand.py
```

`hand/` 是 MCP 服务和执行程序，`bench/` 是底层操控循环和桌面测试，`results/` 是每一次运行的记录。

## 许可证

[Apache License 2.0](LICENSE)
