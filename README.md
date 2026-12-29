<div align="center">

# Aladdone

**Forms and routine work for AI agents, on web pages and in Mac apps, cheaper with every repeat.**

[![License](https://img.shields.io/badge/license-Apache_2.0-blue)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.12_%7C_3.13-blue)](requirements.txt)
[![MCP](https://img.shields.io/badge/MCP-server-8A2BE2)](https://modelcontextprotocol.io)
![Platform](https://img.shields.io/badge/platform-macOS_%7C_Windows_%7C_Linux-lightgrey)

[Quick start](#quick-start) · [How it works](docs/how-it-works.md) · [Benchmarks](#benchmarks) · [Comparison](#comparison) · [中文](README.zh-CN.md)

</div>

Aladdone is an MCP server that lets the AI assistant you already use, such as Claude Code, get repetitive work done: fill in forms on web pages and in Mac apps, click through multi-step jobs, and test web apps. It remembers how a job is done, learns from your corrections, and stops before anything that cannot be undone.

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/curve-en-dark.svg"><img alt="Tokens per form over ten repeats: Aladdone falls to zero, Playwright MCP does not fall" src="docs/img/curve-en-light.svg"></picture>

<sub>Forms hold 9 to 22 values, so tokens are divided by the number of values. Mean over all ten forms: 4,529 tokens per form with Aladdone, 691,736 with Playwright MCP, driven by the same model with the same data; right were 30 and 29 of 30. The second number includes repeated context, which servers can cache. Tokens of the assistant that calls Aladdone are not in this chart, they are under [Benchmarks](#benchmarks).</sub>

## What it does

| job | what you say | what you get back |
|---|---|---|
| **Fill in a form** | "Fill in the purchase request for the new team. Do not send it." | every value read back from the page, and the fields still empty |
| **Fill in a Mac app** (optional) | "Put this supplier into the open window of the stock program. Ask me before you save." | every value read back from the window, and a stop before "Save" |
| **Work through pages** | "Create this order and tell me its number." | what was pressed, what the page shows now |
| **Test a web app** | "Create an express order for 12 office chairs and check that the total is 1683.00 EUR." | whether the expected text is there, and whether a failure is the page's fault or its own |

## Features

- **Learns while it works.** A field filled in correctly twice, or a job done the same way twice, is repeated by a program from then on, with no model and no tokens.
- **Learns from corrections.** Say "the delivery instructions are in the wrong field" and it remembers. No approval dialogs, no recording step.
- **Works inside your conversation.** Your assistant keeps the context and finds the data; Aladdone does the typing and clicking. Any model behind an MCP client will do.
- **Uses your own browser.** It works in a separate window of your default browser, with the logins you already have, and touches no other tab. While a form is filled in, nothing is saved on the server.
- **Works in Mac apps too.** With `--desktop` it also fills in and presses buttons in programs outside the browser, through the open-source [Cua Driver](https://github.com/trycua/cua). It reads the controls of the window and takes no pictures of your screen.
- **Works by voice, too.** Say "I'll tell you what to do on this page" and a small window listens: each sentence is carried out at once, speaking again interrupts, and your conversation gets back what was said and done. It asks aloud before it presses anything that saves, sends or deletes.
- **Verifies every value.** Each field is read back after it is filled in.
- **Safe by default.** Submit, send, pay and delete buttons are pressed only if you name them. In Mac apps it asks before every button that is not plainly harmless, such as "Next" or "Search".
- **Private memory.** Three readable text files on your machine, with field names and your rules, not the values you enter.

![Filling in a practice order form](docs/demo.gif)

<sub>A practice form filled in within 4 seconds and without a model. It stops before "Create order".</sub>

## Quick start

You need macOS, Windows or Linux, [Claude Code](https://claude.com/claude-code) and Chrome 144 or newer. No Python, no setup.

**1. Install**

```bash
curl -fsSL https://github.com/callzhang/aladdone/releases/latest/download/install.sh | sh
```

On Windows, in PowerShell:

```powershell
irm https://github.com/callzhang/aladdone/releases/latest/download/install.ps1 | iex
```

It downloads the program for your system (25 to 53 MB, with a progress bar) and registers it with Claude Code. Stopped halfway? Run it again, it goes on from there. The same command updates.

To work in Mac apps as well (macOS 14 or newer), add `--desktop`. That also puts Cua Driver into your Applications folder, another 63 MB:

```bash
curl -fsSL https://github.com/callzhang/aladdone/releases/latest/download/install.sh | sh -s -- --desktop
```

**2. Try it.** Start Claude Code anew and say:

> Use aladdone to fill in the practice form: 12 office chairs for Elmstead Labs, 18 February 2027, express. Do not send it.

**3. Let it use your browser, once.** The first time, Chrome does not let it in yet. On macOS it opens the page with the switch for you; on Windows and Linux open `chrome://inspect/#remote-debugging` yourself. Turn on "Allow remote debugging for this browser instance", tell your assistant to go on, and click "Allow" when Chrome asks. macOS may also ask whether Chrome may find devices on local networks; Aladdone does not need that.

A window opens, the form is filled in and left there for you to check. The practice form comes with the package and is served on your computer only.

Chrome asks again in each new conversation. **Its permission covers the whole browser**; Aladdone keeps to its own window, but switch it off again when you do not need it. Aladdone has to run on the computer the browser is on.

**4. Only for Mac apps: one switch, once.** Open a program with a form, for example Contacts with a new card, and say:

> Use aladdone to fill in the open card in Contacts: Ada Elmstead, Leeds. Do not save it.

macOS then asks whether "CuaDriver" may control this computer: click "Open System Settings", turn CuaDriver on and tell your assistant to go on. It needs no permission to record the screen. **This switch lets Cua Driver operate every program of your account**; turn it off again when you do not need it.

Filling in needs no model, nor does pressing buttons in Mac apps. Working through web pages and testing do: see [Configuration](#configuration).

<details>
<summary>Other MCP clients, from source, servers without a desktop</summary>

**As a plugin from the marketplace**, without a script: `claude plugin install aladdone --marketplace callzhang/aladdone`. The first start of Claude Code then fetches about 100 MB and shows no progress.

**Claude Desktop and other clients that take MCP bundles:** `aladdone.mcpb` from the [releases](https://github.com/callzhang/aladdone/releases). Tried in Claude Code only.

**From source**, with Python 3.12 or newer:

```bash
git clone https://github.com/callzhang/aladdone.git && cd aladdone
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
claude mcp add --scope user aladdone -- "$PWD/.venv/bin/python" "$PWD/hand/server.py"
```

**Cua Driver** is a separate program under the MIT licence. One that you installed yourself is left as it is; the one that comes with `--desktop` is kept up to date by the same command, and its usage counts to its makers are switched off. To remove it, delete `/Applications/CuaDriver.app`.

**On a Linux server without a desktop**, or with `ALADDONE_BROWSER=private`, it starts a fresh browser without logins. That runs from source only and needs:

```bash
sudo apt install xvfb openbox dbus at-spi2-core libglib2.0-bin python3-gi gir1.2-atspi-2.0 xclip xdotool libx11-6 libxtst6
```

</details>

## Usage

You do not call the tools yourself. Say what you want; your assistant picks the tool. A typical form goes like this:

| step | you or your assistant | tool |
|---|---|---|
| 1 | You: "Fill in the purchase request at https://… for the new team. Do not send it." | |
| 2 | The assistant sees what the form asks for, and what you said about it earlier | `look` |
| 3 | It collects the values from your chat and files and hands them over by name | `do` |
| 4 | You: "The delivery instructions belong into *Reason*." It is put right and remembered | `do` with `corrects` |
| 5 | You: "Always write the supplier into *Notes*." The rule is kept for the next times | `note` |
| 6 | You check the form. Only if you say so is "Submit" pressed | `do` with `allow` |

### Tools

| tool | what it does | main inputs |
|---|---|---|
| `look` | opens a form and lists its fields, choices, required fields, current values, buttons (Mac apps) and your earlier rules; enters nothing | `url`, or `app` for a Mac app |
| `do` | carries out one job: fill in a form, go through steps, run a test | `goal`, `values`, `url`; `app` and `press` for a Mac app and its buttons; `expect` for texts that must appear; `allow` for buttons that cannot be undone; `corrects` for a correction by you |
| `talk` | you operate the open page by speaking; lasts until you end it in its window | `url`, `background`: what the conversation knows that helps to understand you |
| `note` | keeps, replaces or forgets a rule you stated | `text`, `replaces` |
| `skills` | lists the jobs it has learned | |
| `confirm` | marks a learned job as right, or forgets it | `skill`, `good` |
| `stop` | stops the running job | |
| `close` | closes Aladdone's window, with what is not sent; without it the window stays open for you | |

MCP clients show them with the server's name in front, for example `mcp__aladdone__look` in Claude Code.

### Configuration

Filling in fields that can be told by their names needs no model. For everything else (pressing its way through pages, tests, fields without a clear name), set a vision model behind an OpenAI-style API. Qwen3.8-27B on vLLM is the one tested. For working by voice, also name a speech recognition model at the same address (`asr_model`, used through `/audio/transcriptions`); Qwen3-ASR is the one tested. Give them at installation; the same command also adds it later (add `--config llm_key=…` if it needs a key):

```bash
curl -fsSL https://github.com/callzhang/aladdone/releases/latest/download/install.sh | sh -s -- --config llm_url=http://my-server:8000/v1 --config llm_model=my-model
```

From source, set these variables:

| variable | meaning | default |
|---|---|---|
| `LLM_URL` | address of the API | `http://127.0.0.1:8900/v1` |
| `LLM_MODEL` | name of the model | `qwen3.8-27b` |
| `LLM_API_KEY` | key, never written to disk | |
| `ASR_MODEL` | name of the speech recognition model; `ASR_URL` if it is at another address | |
| `ALADDONE_BROWSER` | `default`: your default browser; `private`: a fresh one without logins (Linux); or the folder with the user data of another browser | `default`, without a desktop `private` |
| `HAND_BOOK` | where the memory is kept | `~/.local/share/computer-use-hand/skills.json` |

## How it works

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/flow-en-dark.svg"><img alt="How Aladdone works" src="docs/img/flow-en-light.svg"></picture>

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

### Testing a web app

A practice office site, 80 jobs with memory and the same 80 without; 32 of the 80 had a planted fault, and the site was redesigned after the sixth of every ten jobs:

| | with memory | without memory |
|---|---|---|
| entered right, and fault found or rightly not reported | 80 / 80 | 80 / 80 |
| tokens per job, all ten times | **4,574** | 9,932 |
| tokens per job, 4th to 6th time | **0** | 9,824 |
| tokens per job, 7th and 8th time, just redesigned | 8,385 | 10,484 |
| median time, 1st time | 9.3 s | 9.4 s |
| median time, 4th to 6th time | **4.2 s** | 8.9 s |
| median time, 7th and 8th time, just redesigned | 8.6 s | 8.9 s |
| median time, 10th time | 4.7 s | 8.5 s |

Small samples on invented forms and pages, on a busy machine. Playwright MCP is a general browser tool and does far more than forms. Setup, raw runs and unfavourable results: [How it works](docs/how-it-works.md#4-experiments), [all experiments](docs/experiments.md).

## Comparison

| | works in your conversation | learns while in use | learns from corrections | repeats without a model | stops before submit | desktop apps | systems |
|---|---|---|---|---|---|---|---|
| **Aladdone** | ✅ | ✅ per field | ✅ | ✅ | ✅ | macOS, through Cua Driver | macOS, Windows, Linux |
| Playwright MCP | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | all |
| Munim | ✅ | – | – | ✅ after recording | per site | ✅ | all |
| Cua Driver | ✅ | – | – | – | – | ✅ | all |
| OpenSkydive (Mars) | ✅ | – | – | – | ✅ task interface | ✅ | macOS, Windows |
| Shulu | ✅ | ❌ | – | ✅ saved recipes | marked recipes | ❌ | macOS, Linux |
| Cohand | ✅ | – | – | – | optional | ❌ | macOS, Linux |
| OpenAI Skydive | ❌ own session | – | – | – | ✅ | ✅ | macOS, Windows |

<sub>From the projects' own documentation, 27 December 2026. "–": not found there. Sources and more projects: [docs/comparison.md](docs/comparison.md).</sub>

## Limitations

- Web pages: in Chrome on macOS 15 (Apple and Intel chips), Linux, and Windows Server 2022 and 2025; not yet on a Windows 10 or 11 desktop. Other browsers built on Chrome are untested. On Windows it works on web pages only, not in programs. The jobs under Benchmarks were run on Linux.
- Mac apps: tried on macOS 15 (Apple and Intel chips) with a practice form and the fields of Contacts, not yet with business software. Date fields cannot be read back and are left to you. Some buttons, such as "Done" in Contacts, cannot be pressed from outside. Many programs keep what is typed at once, so "nothing is saved while filling in" holds for web pages only. What it sees are the names the program gives its fields; some are unclear.
- In your own browser it cannot see into frames that come from another site. A question of the page such as "Really delete?" is answered with no and reported to you.
- "Nothing is saved while filling in" goes by the names of the requests and covers its own window until the job is done. Pages that save over other channels, such as WebSocket, are not covered.
- The program knows that a value is in a field, not that it is true. **Look the form over before you submit it.**
- "Stops before submit" goes by the words on the button, in English and Chinese.
- Voice: tried with synthetic English speech on the practice office only, not yet with people, accents or a noisy room. Names can be misheard. The recording of each sentence goes to the speech model you set.
- Not a general desktop agent: on 60 unseen desktop tasks it solved 48%, the best of the others 72% ([details](docs/experiments.md#results)).

## Roadmap

- [x] Use your own logins, with nothing saved while a form is filled in
- [x] macOS, and a package that needs nothing else
- [x] Mac apps, as an option
- [x] Windows, for web pages
- [x] Operating a page by voice
- [ ] Windows programs
- [ ] Trials on real internal systems

## Contributing

Issues and pull requests are welcome; for larger changes please open an issue first. Run the checks, which need no model:

```bash
cd hand && ../.venv/bin/python test_hand.py
```

`hand/` holds the MCP server and the executor, `bench/` the control loop and the desktop benchmarks, `results/` every run.

## License

[Apache License 2.0](LICENSE)
