<p align="center"><img src="docs/logo.svg" width="180" alt="Aladdone logo: a magic lamp whose smoke turns into a check mark"></p>

# Aladdone

*Aladdin + done: you say it, it gets done.*

**A hand for the AI conversation you already have.** Aladdone fills in web forms for Claude Code (or any other MCP client), reads back what is really in the page, never presses "submit" on its own, and needs fewer tokens the more often it does the same kind of form.

[中文说明](README.zh-CN.md) · [Comparison with Skydive and others](#how-it-compares) · [All experiments](docs/experiments.md)

![The hand filling in a practice order form without any request to a model](docs/demo.gif)

<sub>A practice form, filled in by the names of its fields: 4 seconds, no request to a model. It stops before "Create order".</sub>

## What it is for

You talk to your assistant as usual: "fill in the purchase request for the new team, do not send it". The assistant knows the background and finds the data in your files. The hand does the clicking.

- **It borrows your conversation instead of starting a new one, whatever model that runs on.** Context, files and judgement stay where they are. The hand gets one job and returns evidence.
- **It gets better and cheaper with use.** What went into which field, how the form behaves and what you said about it are kept in three small text files. A field that was right twice is filled in by the program, without a model.
- **It learns from what you say in passing.** "You put the delivery instructions into the wrong field" is enough. It compares the form before and after the correction and keeps the difference. It does not ask you to approve every step.
- **It says what it did, not what it thinks.** Every value is read back from the page. Buttons such as submit, send, pay or delete are pressed only if the job allows them by name.

It is **not** a better general desktop agent. On desktop tasks it had never seen, it did worse than others ([numbers](#measured)).

## Quick start

Written on Ubuntu 24.04 with Python 3.13; the steps below were followed from a fresh clone with Ubuntu's own Python 3.12, and all checks passed there. The hand brings its own private screen, so the machine needs no desktop.

```bash
sudo apt install xvfb openbox dbus at-spi2-core libglib2.0-bin python3-gi gir1.2-atspi-2.0 xclip xdotool libx11-6 libxtst6 python3-venv
# and Google Chrome: https://www.google.com/chrome
git clone https://github.com/callzhang/aladdone.git
cd aladdone
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Add it to Claude Code:

```bash
claude mcp add --scope user hand -e LLM_API_KEY=none -- "$PWD/.venv/bin/python" "$PWD/hand/server.py"
```

Try it on the practice site, which is invented and lives in memory:

```bash
python3 hand/office.py --port 8123
```

Then, in a new Claude Code conversation:

> Use the hand to fill in a new order at http://127.0.0.1:8123/#new : 12 office chairs for Elmstead Labs, 18 February 2027, express. Do not send it.

**With or without a model of its own.** Filling in a form by the names of its fields needs none, so the lines above are enough. For everything else (pressing its way through pages, forms whose fields cannot be told by name) the hand asks a vision model behind an OpenAI-style service. It was built and tested with Qwen3.8-27B on vLLM; other models are untested.

| variable | meaning | default |
|---|---|---|
| `LLM_URL` | address of the service | `http://127.0.0.1:8900/v1` |
| `LLM_MODEL` | name of the model | `qwen3.8-27b` |
| `LLM_API_KEY` | key; never written to disk by this program | |
| `HAND_BOOK` | where the skills are kept; the other two files lie beside it | `~/.local/share/computer-use-hand/skills.json` |

### The tools a conversation gets

| tool | what it does |
|---|---|
| `hand_look` | opens a page and lists its fields, choices, what they hold now, and what you said about this form earlier |
| `hand_do` | does one job; `fill_only` fills in and presses nothing at the end; `corrects` marks a correction by the user |
| `hand_note` | keeps a rule you gave, replaces or forgets an old one |
| `hand_confirm`, `hand_skills` | confirms or drops what was learned; lists it |
| `hand_stop`, `hand_close` | stops the job; closes the browser |

## How it learns

The model never changes. Only these files do; they can be read, edited and deleted.

| file | example | trusted when |
|---|---|---|
| `skills.json` | "the value *what to buy* goes into the field *Name of purchase*" | right twice, or corrected by you once |
| `forms.json` | the choices of a list, fields that appear late, "delivery instructions belong into *Reason*, not into *Notes*" | seen in the page |
| `notes.json` | "write the supplier's name into *Notes*, accounting needs it" | you said so; a newer rule replaces the older one |

Kept are names of fields and values, never the values themselves, except in what you say: rules and corrections are kept in the conversation's words, which are asked to leave data out. When a page is redesigned and a step no longer fits, the model takes over and the new way is learned.

The program can see that a value is in a field. It cannot see that the value is right. **If nobody notices a mistake, it is learned like a success. So look the form over before you send it.**

## How it compares

With tools that could take its place: a conversation calls them to work with web pages or a desktop. Skydive cannot be called that way and is listed because the project began with it. Taken from the projects' own documentation on 27 December 2026; sources and more projects are in [docs/comparison.md](docs/comparison.md). "–" means that we did not find it there, not that it cannot be done.

**What it is good at**

| | works inside a conversation you already have, with the model of your choice | learns while in use, field by field | learns from corrections in the chat | repeats without a model | tokens when repeated | reads every field back | stops before "submit" |
|---|---|---|---|---|---|---|---|
| **Aladdone** | **yes** (MCP) | **yes** | **yes** | **yes**, for the fields it has learned | **fall by themselves**, [measured](#measured) | yes | yes, unless the job allows it |
| Playwright MCP | yes (MCP) | no | no | no | it keeps nothing between jobs | the model has to look | no |
| Munim | yes (MCP) | – | – | after recording it | – | yes | can ask, per site |
| Cua Driver | yes (MCP) | – | – | – ¹ | – | says whether an action took effect | – |
| OpenSkydive (Mars) | yes (MCP) | – | – | – | – | – | its task interface asks |
| Shulu | yes (MCP) | no, a recipe has to be saved | – | yes, saved recipes | – | checks the end result | yes, for recipes marked as changing data |
| Cohand | yes (command line) | – | – | – | – | – | off unless you turn it on |
| OpenAI Skydive | **no**, a session and a model of its own | – | has a memory; how it learns is not described | – | paid by time, not by token | – | yes |

**What it lacks**

| | systems | desktop programs | your own logins |
|---|---|---|---|
| **Aladdone** | **Linux only** | **no** | **not yet** |
| Playwright MCP | all | no | yes |
| Munim, Cua Driver | all | yes | yes |
| OpenSkydive (Mars) | macOS, Windows | yes | not checked |
| Shulu | macOS, Linux | no | yes, after signing in once |
| Cohand | macOS, Linux | no | yes |
| OpenAI Skydive | macOS, Windows | yes | not checked |

<sub>¹ It records what was done, but its documentation says to read the window again and choose fresh targets before repeating anything.</sub>

Working inside your conversation with any model sets it apart from Skydive, not from the other tools. Learning by itself, one field at a time and from what you say, is what we did not find in the documentation of these tools. Commercial assistants outside this list do advertise learning from corrections.

**"The model of your choice", more exactly.** The conversation can use any model whose program speaks MCP; tried were Claude (in Claude Code) and Qwen3.8-27B. The hand itself needs no model for fields it can name; for the rest it asks a vision model behind an OpenAI-style service, of which only Qwen3.8-27B was tried.

## Measured

**In a real conversation, next to Playwright MCP.** The same Claude Code, the same invented purchase form with drop-downs, a calendar, a search window for people and a table, the same data; 8 forms each, in every one a new conversation that finds the data in files.

| | with this hand | with Playwright MCP |
|---|---|---|
| right in the end | 8 of 8 | 8 of 8 |
| sent without being asked | 0 | 0 |
| tokens read per form | **140,426** | 605,029 |
| cost per form at list price | **$0.08** | $0.28 |
| requests to Claude per form | **12** | 22 |
| median time | 64 s | 88 s |
| the user had to state the same rule | 2 times, once per series | 4 times |

Most of this saving is there from the first form on, because a program does the clicking; it does not come from learning. One form, one Claude model, few runs, on a machine that was busy with other work, so take the times as rough. Playwright MCP can do far more than fill in forms.

**The more often, the fewer tokens.** The same kind of form ten times in a row, data given, mean of three series (`results/forms.jsonl`):

| tokens the hand needs | 1st | 2nd | 3rd to 8th | 9th and 10th |
|---|---|---|---|---|
| with memory | 15,529 | 14,568 | 2,189 to 2,869 | **0** |
| without memory | 14,143 | 17,537 | 8,893 to 33,563 | 16,373 and 15,280 |

It falls in steps, because a field is trusted once it was right twice. These are the hand's own tokens. A conversation that has to find the data in files still has to read them: there it went from 36,543 for the first form to 22,762 on average for the second to tenth, and did not fall further (without memory 31,160 and 37,922).

**Over all ten forms:**

| tokens per form | without memory | with memory | 10th time |
|---|---|---|---|
| invented purchase form, 9 to 22 values | 17,325 | **4,529** | **0** |
| copy of a real form, 27 fields | 45,061 | **13,010** | **0** |

Right were 29 and 26 of 30 without memory, 30 and 30 of 30 with it. When the conversation has to find the data itself, reading the files remains, and the saving is smaller: 37,246 against 24,140.

**What it is not good at.** 60 desktop tasks of kinds it had not seen (LibreOffice, files, browser settings), all with the same local model:

| | right | tokens per task |
|---|---|---|
| OSWorld's Qwen agent | **72%** | 75,318 |
| Opensky | 53% | **27,443** |
| the live loop of this project | 48% | 32,402 |

Everything else, including the runs that went badly, is in [docs/experiments.md](docs/experiments.md).

## Limits

- Web pages only, Linux only, and only fields and buttons that the browser reports to its accessibility interface.
- The connector uses a private browser without your logins. A mode in which you sign in and the page is then read-only exists (`hand/hold.py`) but is not connected yet.
- "Never submits" goes by the words on a button, in English and Chinese. A button with only a picture is not recognised.
- On a very busy machine the browser can answer too late. The hand then reports that it is stuck, sometimes with the misleading reason that a link or field does not exist. It happened in 3 of 13 checks at a load of about 60 on 32 cores; the same checks passed when repeated.
- Most tests use invented forms and a user played by a program.
- What your assistant reads goes to the assistant's provider, as always. The hand itself sends pictures of the page only to the model service you set.

## Working on it

```bash
cd hand && ../.venv/bin/python test_hand.py          # checks, no model needed; the form checks need APPROVAL_LIB, see hand/approval.py
```

| folder | what is in it |
|---|---|
| `hand/` | the hand, its connector, practice sites, and the experiments with conversations |
| `bench/` | the live control loop underneath, and the comparison with other desktop agents |
| `results/` | every run, also the bad ones |
| `docs/` | [all experiments](docs/experiments.md), [sources of the comparison](docs/comparison.md) |

Most wanted: macOS and Windows, a safe way to use your own logins, and trials on real systems by other people. Please open an issue first.

## Licence

[Apache License 2.0](LICENSE). You may use, change and pass on the code, also commercially, as long as you keep the licence and the notices and say what you changed. Contributors grant a licence to their patents that cover their contributions; it ends for anyone who sues over patents in this work. Unless you say otherwise, what you contribute comes under the same licence.

The programs it is compared with, the model and the packages it needs have licences of their own.
