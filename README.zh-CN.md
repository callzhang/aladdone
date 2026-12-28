<div align="center">

# Aladdone

**让 AI 助手替你填表，同一种表填得越多越省。**

[![许可证](https://img.shields.io/badge/license-Apache_2.0-blue)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.12_%7C_3.13-blue)](requirements.txt)
[![MCP](https://img.shields.io/badge/MCP-server-8A2BE2)](https://modelcontextprotocol.io)
![平台](https://img.shields.io/badge/platform-Linux-lightgrey)

[快速开始](#快速开始) · [工作原理](docs/how-it-works.zh-CN.md) · [实测](#实测) · [对比](#对比) · [English](README.md)

</div>

Aladdone 是一个 MCP 服务，替你正在用的 AI 助手（例如 Claude Code）填写网页表单。它记得哪个值该填哪一栏，会从你的纠正中学习，并在“提交”之前停下。

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/curve-zh-dark.svg"><img alt="连填十次，每张表用的 token：Aladdone 降到零，Playwright MCP 没有下降" src="docs/img/curve-zh-light.svg"></picture>

<sub>每张表有 9 到 22 个值，所以按值的个数平均。十张平均下来，Aladdone 每张 4,529 token，Playwright MCP 每张 691,736；两边用同一个模型、同样的数据，分别填对 30/30 和 29/30。后一个数字包含重复读入的上下文，服务器可以缓存。调用 Aladdone 的助手自己用的 token 不在这张图里，见[实测](#实测)。</sub>

## 特点

- **边用边学。** 一栏填对两次，以后就由程序直接填，不调用模型，不花 token。
- **从纠正中学。** 说一句“送货要求填错栏了”，它就记住了。不用逐步审批，也不用先录制。
- **就在你现有的对话里用。** 助手掌握背景、查找数据，Aladdone 负责输入和点击。只要客户端支持 MCP，用什么模型都行。
- **逐栏核对。** 每一栏填完都从页面上读回来检查。
- **默认安全。** 提交、发送、付款、删除这类按钮，没有点名允许就不按。
- **记忆留在本机。** 只有三个能直接打开看的文本文件，存的是栏位名称，不存表单数据。

![填写练习订单](docs/demo.gif)

<sub>4 秒填完一张练习表单，没有调用模型，停在“Create order”之前。</sub>

## 快速开始

需要 Linux、Python 3.12 或更新版本，以及 [Google Chrome](https://www.google.com/chrome)。机器上不需要桌面。

```bash
sudo apt install xvfb openbox dbus at-spi2-core libglib2.0-bin python3-gi gir1.2-atspi-2.0 xclip xdotool libx11-6 libxtst6 python3-venv
git clone https://github.com/callzhang/aladdone.git
cd aladdone
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

加进 Claude Code：

```bash
claude mcp add --scope user aladdone -e LLM_API_KEY=none -- "$PWD/.venv/bin/python" "$PWD/hand/server.py"
```

<details>
<summary>其他 MCP 客户端</summary>

```json
{
  "mcpServers": {
    "aladdone": {
      "command": "/path/to/aladdone/.venv/bin/python",
      "args": ["/path/to/aladdone/hand/server.py"],
      "env": { "LLM_API_KEY": "none" }
    }
  }
}
```

</details>

启动练习网站：

```bash
python3 hand/office.py --port 8123
```

然后新开一个对话，说：

> 用 aladdone 在 http://127.0.0.1:8123/#new 填一张新订单：Elmstead Labs，12 把 Office chair，2027 年 2 月 18 日送到，加急。先别提交。

## 使用

### 工具

| 工具 | 用途 |
|---|---|
| `hand_look` | 打开表单，列出栏位、选项、当前内容，以及以前记下的事 |
| `hand_do` | 填表，或在页面上完成其他操作；`corrects` 表示这次是用户在纠正 |
| `hand_note` | 记下、替换或忘掉用户说的规则 |
| `hand_skills`、`hand_confirm` | 列出学会的内容；确认或删除 |
| `hand_stop`、`hand_close` | 停止任务；关闭浏览器 |

### 配置

认得出名字的栏位不需要模型。其他操作要配一个看得懂图的模型，走 OpenAI 格式的接口；目前测过的是 vLLM 上的 Qwen3.8-27B。

| 变量 | 含义 | 默认值 |
|---|---|---|
| `LLM_URL` | 接口地址 | `http://127.0.0.1:8900/v1` |
| `LLM_MODEL` | 模型名 | `qwen3.8-27b` |
| `LLM_API_KEY` | 密钥，不会写到磁盘 | |
| `HAND_BOOK` | 记忆存放位置 | `~/.local/share/computer-use-hand/skills.json` |

## 工作原理

```mermaid
flowchart LR
  A["你的助手"] -- "按名称给出数据" --> E{"这一栏<br/>学会了吗？"}
  E -- 会 --> P["程序直接填<br/>0 token"]
  E -- 不会 --> M["视觉模型"]
  P --> V["读回核对"]
  M --> V
  V -- "结果和证据" --> A
  V -- "填对两次" --> K[("记忆")]
  A -- "用户的纠正" --> K
  K --> E
```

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

样本不多，表单是虚构的，测试时机器也很忙。Playwright MCP 是通用浏览器工具，能做的远不止填表。测试方法、原始记录和不利的结果见[工作原理](docs/how-it-works.zh-CN.md#4-实验)和[全部实验（英文）](docs/experiments.md)。

## 对比

| | 在现有对话里用 | 边用边学 | 从纠正中学 | 重复时不用模型 | 提交前停下 | 桌面程序 | 系统 |
|---|---|---|---|---|---|---|---|
| **Aladdone** | ✅ | ✅ 按栏位 | ✅ | ✅ | ✅ | ❌ | Linux |
| Playwright MCP | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | 全部 |
| Munim | ✅ | – | – | ✅ 要先录制 | 按网站设置 | ✅ | 全部 |
| Cua Driver | ✅ | – | – | – | – | ✅ | 全部 |
| OpenSkydive（Mars） | ✅ | – | – | – | ✅ 任务接口 | ✅ | macOS、Windows |
| Shulu | ✅ | ❌ | – | ✅ 存好的流程 | 标记过的流程 | ❌ | macOS、Linux |
| Cohand | ✅ | – | – | – | 可打开 | ❌ | macOS、Linux |
| OpenAI Skydive | ❌ 独立会话 | – | – | – | ✅ | ✅ | macOS、Windows |

<sub>内容来自各项目自己的文档，查阅日期 2026 年 12 月 27 日。“–”表示文档里没找到。出处和更多项目见 [docs/comparison.md](docs/comparison.md)。</sub>

## 限制

- 目前只支持 Linux 上的网页表单，浏览器里还没有你的登录。
- 程序能确认值填进了哪一栏，不能确认值本身对不对。**提交前请看一眼。**
- “提交前停下”靠按钮上的中英文字判断。
- 不是通用的电脑操控程序：60 个没见过的桌面任务做对 48%，其他程序里最好的是 72%（[详情](docs/experiments.md#results)）。

## 计划

- [ ] 使用你自己的登录，你同意之前页面只读
- [ ] 支持 macOS 和 Windows
- [ ] 在真实的内部系统上试用

## 参与

欢迎提 issue 和 pull request；较大的改动请先开 issue。检查不需要模型：

```bash
cd hand && ../.venv/bin/python test_hand.py
```

`hand/` 是 MCP 服务和执行程序，`bench/` 是底层操控循环和桌面测试，`results/` 是每一次运行的记录。

## 许可证

[Apache License 2.0](LICENSE)
