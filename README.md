<div align="center">

# Aladdone

**Form filling for AI agents that gets cheaper every time you repeat it.**

[![License](https://img.shields.io/badge/license-Apache_2.0-blue)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.12_%7C_3.13-blue)](requirements.txt)
[![MCP](https://img.shields.io/badge/MCP-server-8A2BE2)](https://modelcontextprotocol.io)
![Platform](https://img.shields.io/badge/platform-Linux-lightgrey)

[Quick start](#quick-start) · [How it works](docs/how-it-works.md) · [Benchmarks](#benchmarks) · [Comparison](#comparison) · [中文](README.zh-CN.md)

</div>

Aladdone is an MCP server that fills in web forms for the AI assistant you already use, such as Claude Code. It remembers which value belongs in which field, learns from your corrections, and stops before "Submit".

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/curve-en-dark.svg"><img alt="Tokens per form over ten repeats: Aladdone falls to zero, Playwright MCP does not fall" src="docs/img/curve-en-light.svg"></picture>

<sub>Forms hold 9 to 22 values, so tokens are divided by the number of values. Mean over all ten forms: 4,529 tokens per form with Aladdone, 691,736 with Playwright MCP, driven by the same model with the same data; right were 30 and 29 of 30. The second number includes repeated context, which servers can cache. Tokens of the assistant that calls Aladdone are not in this chart, they are under [Benchmarks](#benchmarks).</sub>

## Features

- **Learns while it works.** A field filled in correctly twice is filled in by a program from then on, with no model and no tokens.
- **Learns from corrections.** Say "the delivery instructions are in the wrong field" and it remembers. No approval dialogs, no recording step.
- **Works inside your conversation.** Your assistant keeps the context and finds the data; Aladdone does the typing and clicking. Any model behind an MCP client will do.
- **Verifies every value.** Each field is read back from the page after it is filled in.
- **Safe by default.** Submit, send, pay and delete buttons are pressed only if you name them.
- **Private memory.** Three readable text files on your machine, with names of fields and no form data.

![Filling in a practice order form](docs/demo.gif)

<sub>A practice form filled in within 4 seconds and without a model. It stops before "Create order".</sub>

## Quick start

Requires Linux, Python 3.12 or newer and [Google Chrome](https://www.google.com/chrome). No desktop needed.

```bash
sudo apt install xvfb openbox dbus at-spi2-core libglib2.0-bin python3-gi gir1.2-atspi-2.0 xclip xdotool libx11-6 libxtst6 python3-venv
git clone https://github.com/callzhang/aladdone.git
cd aladdone
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Add it to Claude Code:

```bash
claude mcp add --scope user aladdone -e LLM_API_KEY=none -- "$PWD/.venv/bin/python" "$PWD/hand/server.py"
```

<details>
<summary>Other MCP clients</summary>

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

Start the practice site:

```bash
python3 hand/office.py --port 8123
```

Then ask in a new conversation:

> Use aladdone to fill in a new order at http://127.0.0.1:8123/#new : 12 office chairs for Elmstead Labs, 18 February 2027, express. Do not send it.

## Usage

### Tools

| tool | purpose |
|---|---|
| `hand_look` | open a form and list its fields, choices, current values and what is remembered about it |
| `hand_do` | fill in a form or carry out another job on the page; `corrects` marks a correction by the user |
| `hand_note` | keep, replace or forget a rule stated by the user |
| `hand_skills`, `hand_confirm` | list what was learned; confirm or drop it |
| `hand_stop`, `hand_close` | stop the job; close the browser |

### Configuration

Fields that can be told by their names need no model. For everything else, set a vision model behind an OpenAI-style API. Qwen3.8-27B on vLLM is the one tested.

| variable | meaning | default |
|---|---|---|
| `LLM_URL` | address of the API | `http://127.0.0.1:8900/v1` |
| `LLM_MODEL` | name of the model | `qwen3.8-27b` |
| `LLM_API_KEY` | key, never written to disk | |
| `HAND_BOOK` | where the memory is kept | `~/.local/share/computer-use-hand/skills.json` |

## How it works

```mermaid
flowchart LR
  A["Your assistant"] -- "values by name" --> E{"Field<br/>known?"}
  E -- yes --> P["Program<br/>0 tokens"]
  E -- no --> M["Vision model"]
  P --> V["Read back<br/>and verify"]
  M --> V
  V -- "evidence" --> A
  V -- "right twice" --> K[("Memory")]
  A -- "user's correction" --> K
  K --> E
```

Memory is kept per field, not per recording. New rows, missing values and reordered fields therefore do not break it, and when a page changes the model takes over and the new way is learned. The method, the experiments and related work are described in **[How it works](docs/how-it-works.md)**.

## Benchmarks

### First form and practised form

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/firsttry-en-dark.svg"><img alt="Right at the first attempt: 0 of 3 first forms, 27 of 27 later ones" src="docs/img/firsttry-en-light.svg"></picture>

The same kind of form, new data every time, mean of three series:

| | 1st form | 4th to 10th form | the same without memory |
|---|---|---|---|
| tokens to fill in the form | 15,529 | **1,858**, and 0 at the 10th | 18,374 |
| right without a correction ¹ | 0 / 3 | **21 / 21** | 2 / 21 |
| tokens for the whole conversation ¹ | 36,543 | **24,179** | 38,281 |
| median time of the conversation ¹ | 57 s | **43 s** | 56 s |

<sub>¹ The assistant has to find the data in files, and one office rule is known only to the user, who mentions it once.</sub>

### In Claude Code, next to Playwright MCP

The same purchase form and data, 8 forms each, every form in a new conversation:

| | Aladdone | Playwright MCP |
|---|---|---|
| right in the end | 8 / 8 | 8 / 8 |
| right without a correction | **6 / 8** | 4 / 8 |
| tokens read per form | **140,426** | 605,029 |
| cost per form | **$0.08** | $0.28 |
| median time | **64 s** | 88 s |

Small samples on invented forms, on a busy machine. Playwright MCP is a general browser tool and does far more than forms. Setup, raw runs and unfavourable results: [How it works](docs/how-it-works.md#4-experiments), [all experiments](docs/experiments.md).

## Comparison

| | works in your conversation | learns while in use | learns from corrections | repeats without a model | stops before submit | desktop apps | systems |
|---|---|---|---|---|---|---|---|
| **Aladdone** | ✅ | ✅ per field | ✅ | ✅ | ✅ | ❌ | Linux |
| Playwright MCP | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | all |
| Munim | ✅ | – | – | ✅ after recording | per site | ✅ | all |
| Cua Driver | ✅ | – | – | – | – | ✅ | all |
| OpenSkydive (Mars) | ✅ | – | – | – | ✅ task interface | ✅ | macOS, Windows |
| Shulu | ✅ | ❌ | – | ✅ saved recipes | marked recipes | ❌ | macOS, Linux |
| Cohand | ✅ | – | – | – | optional | ❌ | macOS, Linux |
| OpenAI Skydive | ❌ own session | – | – | – | ✅ | ✅ | macOS, Windows |

<sub>From the projects' own documentation, 27 December 2026. "–": not found there. Sources and more projects: [docs/comparison.md](docs/comparison.md).</sub>

## Limitations

- Web forms on Linux only; the browser has none of your logins yet.
- The program knows that a value is in a field, not that it is true. **Look the form over before you submit it.**
- "Stops before submit" goes by the words on the button, in English and Chinese.
- Not a general desktop agent: on 60 unseen desktop tasks it solved 48%, the best of the others 72% ([details](docs/experiments.md#results)).

## Roadmap

- [ ] Use your own logins, with the page read-only until you agree
- [ ] macOS and Windows
- [ ] Trials on real internal systems

## Contributing

Issues and pull requests are welcome; for larger changes please open an issue first. Run the checks, which need no model:

```bash
cd hand && ../.venv/bin/python test_hand.py
```

`hand/` holds the MCP server and the executor, `bench/` the control loop and the desktop benchmarks, `results/` every run.

## License

[Apache License 2.0](LICENSE)
