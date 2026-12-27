# computer-use-streaming

Can a **local Qwen model** drive a desktop from a live screen, in the way of Skydive? This repository holds the control loop, the tests and all results. The model (`qwen3.8-27b`, 27B, on one RTX 5090) is used as it is; everything here is about the program around it.

## How it works

- The model answers with short text commands (`c id12`, `t hello`, `k ctrl+s`). Each one is carried out as soon as its line has arrived.
- The program, not the model, decides when to send a new picture: only when the screen has changed.
- Where the app offers it, the program reads the list of controls through the accessibility interface (AT-SPI) and the model picks a control by its id. Otherwise it gets an enlarged picture.
- After each step the program measures what really changed and tells the model.

## Results

Same model, same fresh private desktops, same judge for every program. A task counts as right only if the saved result is right **and nothing else was damaged**. "Ours" comes in three versions: `ours` (the loop as first built), `ours2` (plus general improvements) and `ours3` (plus right click, ctrl+click, drag and scroll wheel, and fixes of faults found on the way).

**Third batch: 60 tasks of 20 new kinds** (`results/new3.jsonl`), written by an independent agent. Its tasks were not looked at before the run, and the programs were frozen. This is the fairest and latest comparison, and **our loop does not win it**:

| | right | damaged something | tokens per task | tokens per right task | median time |
|---|---|---|---|---|---|
| OSWorld's Qwen agent | **43** (72%) | 6 | 75,318 | 105,095 | 29.3 s |
| Opensky | 32 (53%) | 11 | 27,443 | **51,455** | 8.2 s |
| ours3, with the rest of the mouse | 29 (48%) | 11 | 32,402 | 67,038 | 12.5 s |
| ours2, without it | 23 (38%) | 8 | 27,053 | 70,573 | 13.9 s |

`ours3` solved 11 tasks that `ours2` did not, and lost 5 that it did: better, but not proven (sign test, p = 0.21). The gap to Opensky is within chance (p = 0.68); the gap to OSWorld's agent is not (p = 0.007). The machine was heavily loaded by other work (load about 65 on 32 cores, the same for all four), so times are longer than on a quiet one; the share of right answers did not depend on it.

What the 31 failures of `ours3` show:

- In 22 of them the model said "finished" although the result was wrong, mostly after it had been told what had changed.
- Slides in Impress's side panel are not on the list of controls. The model has to aim at the small pictures by sight, and in two of three "hide this slide" tasks it hid the neighbouring one.
- Drop-down lists in dialogs (paper format) and the filter arrow inside a cell are not handled well.
- 7 ran into the limit of 40 requests, often repeating a click that does nothing.

**Second batch: 60 tasks of 20 other new kinds** (`results/new2.jsonl`), also independent, run before the mouse was completed:

| | right | damaged something | tokens per task | tokens per right task | median time |
|---|---|---|---|---|---|
| OSWorld's Qwen agent | **49** (82%) | 2 | 54,962 | 67,300 | 20.5 s |
| Opensky | 39 (65%) | 4 | 18,076 | **27,810** | 7.6 s |
| ours2 | 29 (48%) | 13 | 21,691 | 44,877 | 7.1 s |
| ours | 19 (32%) | 22 | 12,318 | 38,900 | 5.3 s |

The failures of this batch were then studied, so `ours3` getting 42 of these 60 (`results/dev3.jsonl`) is not a fair result and is not in the table.

**159 earlier tasks** (`results/rivals.jsonl`, `results/plus_frozen.jsonl`, `results/mouse_old.jsonl`). Our loop was developed on tasks of these kinds, so they flatter it:

| | five apps (120) | ten later kinds (30) | known weak points (9) |
|---|---|---|---|
| ours3 | 116 | 28 (tuned on these very tasks) | 3 |
| ours2 | 115 | 26 (tuned on these very tasks) | 5 |
| ours | 111 | 18 | 1 |
| OSWorld's Qwen agent | 89 | 22 | 3 |
| Opensky | 81 | 17 | 3 |
| DeskDive | 33 | 3 | 0 |

Limits: dragging a slide in Impress's side panel works only now and then (the right-click menu does it reliably). 3 tasks per kind, one model, Linux apps only (LibreOffice, Chrome settings, GNOME Files), on a machine that was busy with other work. The other projects ran with settings chosen in their favour where the shared model service needed it (see `bench/rivals.py`). Skydive itself was not run on these tasks; the only direct comparison is on three games of Skydive-Arena, in `results/arena`.

## Running it

Linux with Xvfb, openbox, D-Bus, AT-SPI, LibreOffice, Chrome, Nautilus, bubblewrap and socat; Python 3.13 with httpx, Pillow, numpy, tokenizers (and aiohttp for `proxy.py`). The model is expected behind an OpenAI-style service at `http://127.0.0.1:8900/v1`.

```bash
export LLM_API_KEY=...            # never stored in this folder
cd bench
python test_general.py            # checks without a model
python test_mouse.py              # the same for right click, several items, drag and wheel
python apptask.py --check         # scripted hands: each task can be done and the judge accepts it
RIVALS=<folder> QWEN_TOKENIZER=<tokenizer.json> python rivals.py --set new3 --who ours2,ours3,opensky,osworld --out new3.jsonl
python rivals_summary.py new3.jsonl
```

`RIVALS` holds checkouts of the other projects in `opensky/src`, `osworld/src` and `deskdive/bin`; their code is not part of this repository.

| file | what it is |
|---|---|
| `bench/delta.py` | the live loop and its commands |
| `bench/controls.py`, `bench/ax_reader.py` | the list of controls, and what changed after each step |
| `bench/desk.py`, `bench/realdesk.py` | private desktops for the tests |
| `bench/apptask.py`, `bench/newtasks.py`, `bench/newtasks2.py`, `bench/newtasks3.py` | tasks and judges |
| `bench/rivals.py` | the comparison with other projects |
| `results/` | every run, and the summaries |

Left out of the repository: screenshots and event logs of the Skydive-Arena games (third-party screens, local paths) and one log with local paths.
