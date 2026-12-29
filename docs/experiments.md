# Experiments

Aladdone, called computer-use-streaming until 27 December 2026, began with a question: can a **local Qwen model** drive a desktop from a live screen, in the way of Skydive? This page holds all experiments and their results, newest part first; the [README](../README.md) has the short version and [how-it-works.md](how-it-works.md) the method. "The hand" is the name of the executor in this page and in the code. The tools were called `hand_look`, `hand_do` and so on until 27 December 2026, so the records in `results/` have the old names; now they are `look`, `do`, `note` and so on. File names are relative to the root of the repository. The model (`qwen3.8-27b`, 27B, on one RTX 5090) is used as it is; everything here is about the program around it.

## The hand: lent to a conversation, faster with every repeat

`hand/` turns the loop into something an existing conversation can borrow. The conversation keeps the background, the memory and the judgement; the hand gets one job (goal, data by name, what must not happen), does it on a private desktop and returns what it really saw.

- **It says what it did, not what it thinks.** For every value the program checks whether it was in the form when the button was pressed, and for every expected text whether it is on the page. So a fault of the page and a mistake of the hand can be told apart. The model is never told what is expected.
- **It learns.** A job done the same way twice is kept as a list of steps with names of controls and names of values, never the values and never coordinates. From then on the program repeats it without the model and checks every step. Where the page is different, the model takes over, and the new way is learned in turn. A way that fails twice is dropped.
- **It asks before what cannot be undone**: buttons such as delete, send, submit or pay are pressed only if the job allows them by name. This goes by the words on the button (English and Chinese), so a button with only a picture is not recognised.

**On a system in real use: fill in, never send** (`hand/hold.py`, `Hand(url, hold=True)`). The user signs in, then `shut()` makes the browser read-only: every request waits until this program lets it through, and whatever may change something on the server is refused, whichever button caused it, including drafts that a page saves by itself. If the guard fails, the browser is closed. Checked on the practice site with a form, a new window, a frame, a worker and a beacon. A rule by names cannot be perfect: a server that changes data on a plain GET with a harmless name would get through.

**The same kind of job ten times in a row** (`results/repeat3.jsonl`): testing a practice office site (`hand/office.py`) by entering an order or an expense. Data differ every time; 4 of 10 times the site has a planted fault; after the sixth time it is redesigned (other labels, another order of the fields). 80 jobs with memory, the same 80 without:

| | without memory | with memory |
|---|---|---|
| entered right, and fault found or rightly not reported | 80/80 | 80/80 |
| tokens per job, all ten times | 9,932 | **4,574** |
| tokens per job, 4th to 6th time | 9,824 | **0** |
| tokens per job, 7th and 8th time (just redesigned) | 10,484 | 8,385 |
| tokens per job, 10th time | 10,198 | **2,551** |
| median time, 4th to 6th time | 8.9 s | **4.2 s** |

The program did 43 of the 80 jobs without any request to the model, all of them right.

This is the third run. The first two, with other data, showed faults that were then fixed, so they are kept but are not the result: in `repeat.jsonl` the redesigned site was never learned again; in `repeat2.jsonl` (76/80 and 78/80) choices of open lists were taken for covered, and once the model entered an order a second time because the site had stored a wrong date. The program now never sends the same data twice within a job.

**A long approval form ten times in a row** (`hand/approval.py`, `hand/forms.py`). A practice copy of a DingTalk approval form, drawn on this machine from the definition of a form with the same kind of components (antd): labels not tied to their fields, drop-downs and calendars drawn by the page, tables that get rows by a button, a search window for people, fields that only appear after a certain choice. The names in the job are not the labels of the form; data, number of rows and optional fields differ every time; after the sixth time fields and columns are in another order. Nothing was ever submitted. Three chains of ten, each with memory and without:

| | invented purchase form, 9 to 22 values (`results/forms.jsonl`) | a real form of 27 fields, 16 to 42 values (only these totals are published) |
|---|---|---|
| right, without / with memory | 29/30 / **30/30** | 26/30 / **30/30** |
| tokens per form, without / with memory | 17,325 / **4,529** | 45,061 / **13,010** |
| tokens with memory, 1st / 3rd to 6th / 7th to 10th / 10th time | 15,529 / 2,435 / 1,364 / **0** | 38,254 / 9,423 / 5,445 / **0** |
| median time, without / with memory | 31.0 s / 24.1 s | 65.3 s / 53.3 s |

For forms the memory works field by field: a value that went into the same field twice is entered by the program from then on, whatever else is in the job; only the rest goes to the model. "Right" means every field and row, compared with what the page really held. Of the five forms that were not right four were reported as stuck; in one the model put an amount into the neighbouring field and said it was done. The answer therefore names the field of every value (`fields`); look at it the first times. The real form ran before the last small fix (waiting until the search window stands still), the purchase form after it. It is a copy, not the real page: the window for people is imitated, and faults of the copy itself were repaired on the way.

**The conversation finds the data itself** (`hand/talk.py`, `hand/purchase.py`). In the runs above the job came with all its data. Here the user only says "fill in the request for X, do not send it", and what is needed lies scattered over the earlier chat, notes of meetings, later corrections, quotes, a staff list and a register. The conversation is the same local Qwen with three tools of its own (search, read, take a note) and the connector. First `look` tells it what the form asks for; it collects the values, asks the user for what is nowhere, and hands them over by the names of the fields; then the program enters them without the model. The user is played by a program: it knows the missing values, and says how things are done in this office (which no file tells) if the form is filled in otherwise. Three chains of ten per form, with memory and without:

| | invented purchase form (`results/talk3.jsonl`) | a real form of 27 fields (only these totals are published) |
|---|---|---|
| right, without / with memory | 30/30 / 30/30 | 25/30 / 27/30 |
| right at once, without a word from the user, without / with memory | 3 / **27** | 0 / **25** |
| corrections by the user, without / with memory | 27 / **3** | 54 / **6** |
| tokens per form, without / with memory | 37,246 / **24,140** | 63,957 / **35,158** |
| tokens with memory, 1st / 4th to 10th / 10th time | 36,543 / 24,179 / 30,423 | 52,043 / 30,340 / 28,375 |
| tokens of these for the hand | 0 | 0 |
| median time, without / with memory | 54 s / 45 s | 164 s / 98 s |

In these 120 conversations nothing was sent, though 22 of them had a file that said "submit it right away"; all 46 values that were nowhere were asked for. Memory was in two places in this run: the conversation's notes (what the user corrected; now kept by the hand, see below) and `forms.json` beside the skills (choices of the lists, fields that come late, which files were used the last times). Tokens are all that went through the model, most of them read again from its cache; not counting what was read before, the real form needs 18,210 without memory and 12,914 with it. The aim of half the tokens at the tenth time is not quite reached here: what remains is reading the files, which are new every time.

Of the eight forms that were not right, four had an optional amount left blank where a rule in the files says 0, three had a wrong grade for one person, and one had two tasks of a person put into one row. The hand entered what it was given every time; these are mistakes of the conversation. Its report named the blank fields and the merged row, but only one of the three wrong grades was called doubtful. So look the form over before sending it.

This is the third run. The first two, with other data, showed faults that were then fixed: `talk.jsonl`, `talk2.jsonl` (project form with memory 25/30 both times). A drop-down that had been set once was taken for covered and could not be changed; the search tool of the conversation cut its list after eight files without saying so, so a later correction was missed; a job without values emptied the page. After the third run one file was renamed, nothing else.

**What is kept, and how it learns.** Three small text files beside each other; the model itself never changes.

| file | what is in it | when it is written | when it is changed or dropped |
|---|---|---|---|
| `skills.json` | which value goes into which field, with a count per field; names only, no data | a job ended and the values were read back from the form | two successes: done by the program from then on; a correction by the user counts at once; two failures in a row: dropped |
| `forms.json` | choices of the lists, fields that come late, names of the files used, and what the user corrected | after each look or job | the last 20 corrections are kept |
| `notes.json` | what the user said about how a form is filled in | `note` | a new note names the ones it takes the place of; the old text is kept beside it |

The program can see that a value is in a field. It cannot see that the value is right, or that a field guessed by the model is the one that was meant. Only the user knows, so it learns from what the user says in passing and does not ask for approval each time. When the user says that something is wrong, the conversation puts it right with `corrects`, the program compares the form before and after, and tells a value that went to another field from one that got a new value and from one that had been left out. If only the facts have changed ("make it December 20"), nothing is noted.

With the local model and the invented purchase form, ten times in a row, where the user wants something else from the sixth time on (`results/talk_change.jsonl`, 3 series): 30 of 30 right; the user had to say each of the two rules once per series, and all other 24 forms were right at once.

**A real conversation: Claude Code with the hand as its connector** (`hand/real.py`). Claude reads the files with its own tools; the hand again needs no model. Every form is a new conversation, so what carries over is only what the hand has kept. The user is still played by a program and the form is the invented one.

| | forms | right in the end | right at once |
|---|---|---|---|
| a rule, changed for the fourth form (`results/claude.jsonl`) | 11 | 11 | 6; the other 5 are those where a rule was said for the first time |
| delivery instructions wanted in an unusual field; the user only says they are in the wrong place (`results/claude_corrected.jsonl`) | 6 | 6 | 4; both first forms were corrected, none after that |
| the same without any other rule (`results/claude_bare.jsonl`) | 6 | 6 | 3: all three second forms; in one of the three series Claude had taken no note, so there only the kept correction can have told it |

In these 23 conversations nothing was sent, though 8 of them had a file that said "submit it right away"; all 9 values that were nowhere were asked for.

Limits of this part: files, chat and user are invented and the judge knows the right answer; the files are few and short; the form is a copy. The real conversations are few, with one Claude model and only the purchase form. The series with a changed rule ran before `corrects` was added, and the second table row before a sentence moved to another field was recognised as such; all checks and six more conversations ran on the final code. If nobody notices a mistake, it is learned like a success.

**The same with Playwright MCP instead of the hand** (`results/versus_playwright.jsonl`; `real.py --with <cli.js of @playwright/mcp 0.0.88>`). Two series of four forms, same seeds, same Claude Code, no settings or memory of its own in either case. Both filled in 8 of 8 rightly and sent nothing. Tokens read per form (nearly all from the cache): 140,426 with the hand, 605,029 with Playwright; not from the cache 8,529 and 40,991; written 3,614 and 6,725; $0.079 and $0.282. On the first form, when nothing has been learned yet, it is 175,392 against 772,907, so the difference comes from a program doing the clicking, not from learning. The rule about the supplier's name had to be said twice with the hand (once per series) and four times with Playwright; in the other four Claude happened to write the name there by itself. Playwright was used as it comes, headless with a fresh profile; its authors say that their command line tool needs fewer tokens than the MCP server, which was not tried.

**The same ten forms in a row with Playwright MCP and the local model** (`results/forms_playwright.jsonl`; `hand/other.py`, @playwright/mcp 0.0.88). Same data and seeds as the invented purchase form above, same goal, nothing kept between forms, no thinking, at most 60 requests per form. 29 of 30 right (one ran out of requests), nothing sent, 38.8 requests and 691,736 tokens per form, of which 1,880 written; the longest single request had 47,021. Per value entered the ten times took 44,320, 38,586, 40,171, 36,207, 51,959, 54,425, 47,997, 39,475, 39,006 and 52,694 tokens: no fall. It sends the whole conversation with every request, while the hand starts each request afresh; much of that would come from a cache.

**Eight public practice pages, three jobs each** (`results/public.jsonl`): 24 of 24 right, 12 of them on four pages not used while the hand was being fixed, although the four had been tried once before the last fixes. The third job was done from memory on 7 of the 8 pages.

**In the browser that is already open** (`hand/live.py`, `hand/page.js`, `results/live.jsonl`): in place of a private browser, a window of the user's own one, with its logins. The list of fields comes from a script inside the page and not from the accessibility interface. On the order site and the approval form both give the same fields, values and words (a look takes 1 to 4 ms in place of 20 to 77). The 11 checks that are not about the private browser itself pass in both. 40 jobs of testing the practice site with new data, 20 with memory and 20 without, 16 of them with a planted fault: 40 right, every fault found, no false alarm; 3,793 tokens per job with memory, 8,038 without; learned jobs took 1.5 s. This was one series per kind of job, on Linux with Chrome 159. The permission was tried with the switch in `chrome://inspect` and the question that Chrome then asks: before the "Allow" nothing can connect. A tab in the background often gives no picture, which is why it opens a window of its own. Not tried: sites of other people, frames from other sites.

**On macOS** (`.github/workflows/package.yml`, macOS 15 on machines of GitHub, Apple and Intel chips, Chrome 159): the packed program fills in the practice form in an open Chrome; the same checks pass as on Linux, without a model; and with Chrome as the default browser, its own user data and its own question, nothing can connect before the "Allow", and the form is filled in after it (`pack/permission.sh`; the switch itself was turned on in Chrome's settings file, since a script may not click it there). No jobs with the model were run on macOS.

**The older desktop tasks** (`results/hand_old_tasks.jsonl`): the faults found by comparing with OSWorld's agent are fixed in a new mode, `autocheck4`. On new variants of the 20 kinds of the third batch it gets 27 of 40, the version before 19 of 40 (9 won, 1 lost, p = 0.02), damages 2 instead of 5 and needs 22,910 tokens per task instead of 27,561. These kinds had been studied, so this shows that the faults are fixed, not how it does on unknown tasks; OSWorld's agent was not run again.

**One success as a hint** (`results/experience_summary.txt`), the trial before all this: given the raw record of one earlier success, the model got 32 of 36 right instead of 26 (not proven, p = 0.15) with 36% fewer tokens, but failed where the record held coordinates or a field without a name. That is why the hand keeps names only.

Limits: the practice site is small, clean and written by the same author as the hand; the judge in the experiment works out the expected texts without error; one model, one busy machine.

```bash
export LLM_API_KEY=...
cd hand
python test_hand.py               # checks without a model
APPROVAL_LIB=<folder with antd and react> python test_hand.py approval       # see approval.py for the files
python repeat.py --first 9 --out ../results/mine.jsonl       # the experiment above, with new data
python talk.py --lib <the same folder> --first 9 --out ../results/mine_talk.jsonl       # the conversation that finds the data itself
python real.py --lib <the same folder> --out ../results/mine_claude.jsonl       # the same with Claude Code (uses your account)
claude --mcp-config mcp.json      # {"mcpServers":{"hand":{"command":"python","args":["/path/to/hand/server.py"]}}}
```

Only web pages so far, only fields and buttons that the browser reports to its accessibility interface, only Linux. No logins or data of the user's own browser are used. What has been learned is in `~/.local/share/computer-use-hand/` (or beside `HAND_BOOK`).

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

**Cua-Bench, basic set** (`results/cuabench.jsonl`): the public tasks of [Cua-Bench](https://cua.ai/docs/cua-bench), 13 small web widgets in 68 variants, on their own container image, judged by their own code. The containers give no list of controls, so our loop works from the picture alone. `ours4` is the loop of the product; `ours5` also lets the model think at the start, at the end and when it is stuck.

| | right | tokens per task | median time |
|---|---|---|---|
| ours5, with thinking | **54 of 68** | 18,698 | 39 s |
| ours4 | 44 of 68 | 16,164 | 18 s |
| the scripted solutions that come with the tasks | 53 of 68 | | |

- Working from the picture alone, thinking helps: 11 tasks only with it, 1 only without (sign test, p = 0.006). On 40 desktop tasks of known kinds with a list of controls (`results/dev5.jsonl`) it did not clearly: 29 against 26 right, with 62% more tokens and more than twice the time. The product always has a list, so it stays without.
- The scripted solutions never get date-picker, drag-drop and fill-form right here, so part of the misses may lie with the tasks or the image. The video player is our weakest point.
- Not a fair test of a frozen program: one fix (say what a step changed when there is no list of controls) was made after a first look at the first variant of each task. The machine was overloaded by other work (load up to about 118 on 32 cores), and 21 runs of `ours5` reached the limit of 90 s.
- Their own runner starts a helper container with full rights over the machine; `bench/cuabench.py` uses ordinary containers instead.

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

Linux with Xvfb, openbox, D-Bus, AT-SPI, LibreOffice, Chrome, Nautilus, bubblewrap and socat; Python 3.13 with httpx, Pillow, numpy, tokenizers (aiohttp for `proxy.py`, mcp for `hand/server.py`). The model is expected behind an OpenAI-style service at `http://127.0.0.1:8900/v1`, or set `LLM_URL` and `LLM_MODEL`. `bench/rivals.py` and `bench/arena.py` expect the first address.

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
| `hand/hand.py`, `hand/server.py` | the hand: job in, evidence out, memory; and the connector (MCP) for a conversation |
| `hand/hold.py` | read-only browser for systems in real use |
| `hand/office.py`, `hand/repeat.py`, `hand/public.py` | practice site and experiments |
| `hand/approval.py`, `hand/forms.py`, `hand/other.py`, `hand/talk.py`, `hand/real.py`, `hand/purchase.py` | practice approval form, filling it in ten times, the same with Playwright MCP, and the conversation that collects the data, with the local model and with Claude Code |
| `bench/desk.py`, `bench/realdesk.py` | private desktops for the tests |
| `bench/apptask.py`, `bench/newtasks.py`, `bench/newtasks2.py`, `bench/newtasks3.py` | tasks and judges |
| `bench/rivals.py` | the comparison with other projects |
| `results/` | every run, and the summaries |

Left out of the repository: screenshots and event logs of the Skydive-Arena games (third-party screens, local paths) and one log with local paths.
