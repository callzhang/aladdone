# computer-use-streaming

Can a **local Qwen model** drive a desktop from a live screen, in the way of Skydive? This repository holds the control loop, the tests and all results. The model (`qwen3.8-27b`, 27B, on one RTX 5090) is used as it is; everything here is about the program around it.

## How it works

- The model answers with short text commands (`c id12`, `t hello`, `k ctrl+s`). Each one is carried out as soon as its line has arrived.
- The program, not the model, decides when to send a new picture: only when the screen has changed.
- Where the app offers it, the program reads the list of controls through the accessibility interface (AT-SPI) and the model picks a control by its id. Otherwise it gets an enlarged picture.
- After each step the program measures what really changed and tells the model.

## Results

Same model, same fresh private desktops, same judge for every program. A task counts as right only if the saved result is right **and nothing else was damaged**. "Ours, before/after" is this repository's loop without and with the general improvements (`ours`, `ours2`).

**60 tasks of 20 new kinds**, written by an independent agent that did not see how the programs do; our program was frozen before they were run. This is the fairest comparison here, and **our loop does not win it**:

| | right | damaged something | tokens per task | tokens per right task | median time |
|---|---|---|---|---|---|
| OSWorld's Qwen agent | **49** (82%) | 2 | 54,962 | 67,300 | 20.5 s |
| Opensky | 39 (65%) | 4 | 18,076 | **27,810** | 7.6 s |
| ours, after | 29 (48%) | 13 | 21,691 | 44,877 | 7.1 s |
| ours, before | 19 (32%) | 22 | 12,318 | 38,900 | 5.3 s |

**159 earlier tasks** (`results/rivals.jsonl`, `results/plus_frozen.jsonl`). Our loop was developed on tasks of these kinds, so they flatter it:

| | five apps (120) | ten later kinds (30) | known weak points (9) |
|---|---|---|---|
| ours, after | 115 | 26 (tuned on these very tasks) | 5 |
| ours, before | 111 | 18 | 1 |
| OSWorld's Qwen agent | 89 | 22 | 3 |
| Opensky | 81 | 17 | 3 |
| DeskDive | 33 | 3 | 0 |

What the failures on the new kinds show:

- Our loop has only left click, typing and keys (plus opening, selecting and off-screen cells). It has no right click, no ctrl+click, no drag and no scroll wheel. Opensky and OSWorld have these.
- The program reports damage correctly, but the model often still says "finished".

Limits: 3 tasks per kind, one model, Linux apps only (LibreOffice, Chrome settings, GNOME Files), on a machine that was busy with other work. The other projects ran with settings chosen in their favour where the shared model service needed it (see `bench/rivals.py`). Skydive itself was not run on these tasks; the only direct comparison is on three games of Skydive-Arena, in `results/arena`.

## Running it

Linux with Xvfb, openbox, D-Bus, AT-SPI, LibreOffice, Chrome, Nautilus, bubblewrap and socat; Python 3.13 with httpx, Pillow, numpy, tokenizers (and aiohttp for `proxy.py`). The model is expected behind an OpenAI-style service at `http://127.0.0.1:8900/v1`.

```bash
export LLM_API_KEY=...            # never stored in this folder
cd bench
python test_general.py            # checks without a model
python apptask.py --check         # scripted hands: each task can be done and the judge accepts it
RIVALS=<folder> QWEN_TOKENIZER=<tokenizer.json> python rivals.py --set new2 --who ours,ours2,opensky,osworld --out new2.jsonl
python rivals_summary.py new2.jsonl
```

`RIVALS` holds checkouts of the other projects in `opensky/src`, `osworld/src` and `deskdive/bin`; their code is not part of this repository.

| file | what it is |
|---|---|
| `bench/delta.py` | the live loop and its commands |
| `bench/controls.py`, `bench/ax_reader.py` | the list of controls, and what changed after each step |
| `bench/desk.py`, `bench/realdesk.py` | private desktops for the tests |
| `bench/apptask.py`, `bench/newtasks.py`, `bench/newtasks2.py` | tasks and judges |
| `bench/rivals.py` | the comparison with other projects |
| `results/` | every run, and the summaries |

Left out of the repository: screenshots and event logs of the Skydive-Arena games (third-party screens, local paths) and one log with local paths.
