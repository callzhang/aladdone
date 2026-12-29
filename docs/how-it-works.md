# Aladdone: field-level memory for repeated form filling by LLM agents

[中文](how-it-works.zh-CN.md) · [README](../README.md) · [All experiments](experiments.md)

## Abstract

Agents that operate web pages with a language model pay the full price of perception and planning every time, even for a form they have filled in many times. Aladdone is an executor that a conversational agent calls over the Model Context Protocol (MCP). It treats a form as a set of named fields and learns, for each field separately, which named value belongs there. A mapping seen twice, or corrected once by the user, is executed by a program without a model; only the remaining fields go to a model. Every value is read back from the page, and corrections made in passing during the conversation are turned into memory by comparing the form before and after. On an invented purchase form filled in ten times with new data, tokens per form fall from 15,529 to 0 with memory, against a mean of 17,325 without it; the same model with Playwright MCP needs 691,736 on average and shows no such fall. In conversations where one rule is known only to the user, forms that are right without a correction go from 0 of 3 to 27 of 27 after the first form.

## 1. Introduction

Office work is repetitive in its forms and not in its data. A purchase request looks the same every week; the item, the date and the people differ. A browser agent that looks at the page, plans, acts and looks again does not use this: the tenth form costs as much as the first.

Recording and replaying does use it, but a recording is brittle. It breaks when a row is added, an optional field is left out or the fields are reordered, and it cannot take in a remark such as "the delivery instructions belong into *Reason*".

Aladdone makes three choices:

1. **The unit of memory is the field, not the task.** A form with some known and some new fields is filled in partly by the program and partly by the model.
2. **Names are remembered, data are not.** Memory holds "the value *what to buy* goes into the field *Name of purchase*", never the value and never a coordinate.
3. **The user's corrections are the teacher.** A program can verify that a value is in a field, not that it is the right one. So the system learns from what the user says in passing and does not ask for approval each time.

## 2. System overview

<picture><source media="(prefers-color-scheme: dark)" srcset="img/flow-en-dark.svg"><img alt="How Aladdone works" src="img/flow-en-light.svg"></picture>

The agent keeps the background and decides *what* has to be entered. The executor receives one job (goal, values by name, limits), carries it out in a window of the user's browser or in a private one and returns evidence: which value is in which field, which fields are empty, what is on the page.

## 3. Method

### 3.1 The page as a set of named fields

The program reads the page through the accessibility interface of the browser, or in the user's own browser with a script that gives the same list from inside the page. A form is a map

> *F* : (role, name) → value

where fields with the same name are told apart by their order. A row of a table is generalised: `Items 2 Quantity` becomes `Items # Quantity`, so one learned row covers any number of rows. Position on the screen is not part of the key, so reordering the fields does not matter.

### 3.2 Memory

| file | content | written | trusted |
|---|---|---|---|
| `skills.json` | field → name of the value, with a count per field | after a job whose values were all read back | count ≥ 2, or one correction by the user |
| `forms.json` | choices of lists, fields that appear late, which files were used, past corrections | after a look or a job | as seen on the page |
| `notes.json` | rules in the user's words | when the user states a rule | at once; a new rule names the one it replaces |

For a field *f* and a value name *k*, let *n(f, k)* count the jobs in which *f* held the value called *k*. Only jobs count in which every value was found in the form:

```text
after a finished job, for every pair (f, k) read back from the page:
    if memory says f -> k' with k' != k, or k was learned for another field:
        drop the old entry
    n(f, k) = n(f, k) + 1
after a correction that moves k from field g to field f:
    drop g -> k;  n(f, k) = 2
the program fills in f by itself  if  n(f, k) >= 2 and k is among today's values
```

The threshold of two is a deliberate compromise. One success may be a coincidence, for example two amounts that happen to be equal; waiting longer costs tokens. If it is not clear which of two values a field holds, nothing is learned from that job.

### 3.3 Execution: program first, model for the rest

1. **Learned** fields are set by the program.
2. **Values called exactly like a field** go there directly, even the first time. An agent that has read the form first can therefore fill it in without any request to the model of the executor.
3. **The rest** goes to a vision model, which gets a picture and the numbered list of controls and answers with short commands such as `set id7 Rome`. The program scrolls, opens, types or picks, and checks.

Fields that only appear after a certain choice are tried again once the others are filled in. If a learned step no longer fits, the model takes over from that point, and the new way is learned.

### 3.4 Verification

After each entry the field is read again; a value that the page rejected or later emptied is entered once more or reported. The answer to the agent contains what the page holds, not what the model believes. Passwords are never returned.

### 3.5 Learning from corrections

When the user says that something is wrong, the agent repairs the open form with the flag `corrects`. The program compares the form before and after and distinguishes:

| what changed | what is remembered |
|---|---|
| the value moved from field *g* to field *f* | the mapping changes at once |
| a sentence moved out of a longer text | "part of it belongs into *f*, not into *g*" |
| the field got another value | the field was wrong; a warning next time |
| an empty field was filled in | it had been left out |

If only the facts have changed ("make it December 20"), nothing is learned.

### 3.6 Actions that cannot be undone

Buttons whose words mean submit, send, pay, delete and the like (English and Chinese) are pressed only if the job names them. Otherwise the job stops there, with everything filled in, and the agent asks the user. The same data are never sent twice within one job.

### 3.7 Working by voice

`talk` opens a small page beside the one being worked on. That page finds where a sentence begins and ends and sends its sound to the local server of Aladdone (reachable only from this computer and only with the key in its address); a speech model turns it into text, and the vision model turns the text into the same short commands as above. The conversation waits meanwhile and then receives everything that was said and done.

- **Speaking interrupts.** Nothing is carried out from the moment the user begins to speak until it is known what they said. New words replace the running job; what it had not finished is handed on to the next one. If the words cannot be recognised, the job stops and the user is asked to repeat them.
- **Consent is narrower than in 3.6.** A misheard word must not save anything, so buttons that save, create, reset or cancel and buttons without a name are asked about too. A yes counts for one press of that very button on the unchanged page; one spoken before the question, or taken back while it is being understood, does not count.
- **No false "done".** If a sentence led to no action, that is what the user hears.

## 4. Experiments

**Setting.** An invented purchase form with drop-downs, a calendar, a search window for people, a table with a variable number of rows and a field that appears only after a choice; 9 to 22 values. Every form has new data, and from the seventh on fields and columns are in another order. "Right" means that every field and row equals the target, compared with what the page really holds. The model is Qwen3.8-27B everywhere unless stated. Series start with empty memory.

### 4.1 Does the cost fall with repetition?

<picture><source media="(prefers-color-scheme: dark)" srcset="img/memory-en-dark.svg"><img alt="Tokens per form over ten repeats with and without memory" src="img/memory-en-light.svg"></picture>

| tokens per form, mean of 3 series | 1st | 2nd | 3rd to 6th | 7th to 10th | 10th | right |
|---|---|---|---|---|---|---|
| memory on | 15,529 | 14,568 | 2,435 | 1,364 | **0** | 30 / 30 |
| memory off | 14,143 | 17,537 | 15,535 | 19,858 | 15,280 | 29 / 30 |
| Playwright MCP | 650,019 | 565,927 | 692,976 | 732,376 | 1,001,178 | 29 / 30 |

The fall comes in steps because a field is trusted after two successes. From the third form on, 18 of 24 needed no model at all. The reordering at the seventh form cost one of three series a request to the model.

Playwright MCP was given the same data and the same goal, driven by the same model; nothing is kept between its forms. Its tokens go up and down with the length of the forms (57 values in the three tenth forms, 44 in the first); per value they stay between 36,000 and 55,000. The one form that was not right ran into the limit of 60 requests. Its count includes everything the model reads, most of it repeated context that a server can cache. Aladdone's count is that of the executor; what the calling assistant uses is in 4.2 and 4.4. It is a general browser tool, so this measures repeated form filling and nothing else.

### 4.2 Does it get things right sooner?

Here the agent is not given the data. It has to collect them from chat, notes and files, and one office rule is known only to the user, who mentions it when the form comes out wrong.

<picture><source media="(prefers-color-scheme: dark)" srcset="img/firsttry-en-dark.svg"><img alt="Share of forms right at the first attempt" src="img/firsttry-en-light.svg"></picture>

| | first form | 2nd to 10th form |
|---|---|---|
| right without a correction, memory on | 0 / 3 | **27 / 27** |
| right without a correction, memory off | 0 / 3 | 3 / 27 |
| tokens for the whole conversation, memory on | 36,543 | **22,762** |
| tokens for the whole conversation, memory off | 31,160 | 37,922 |

After the correction all 60 forms were right. The cost of a whole conversation does not go to zero: the files are new every time and have to be read.

### 4.3 Does it keep up with change?

- **The user changes a rule** at the sixth form: 0 of 3 right without a correction at that form, 12 of 12 afterwards (`results/talk_change.jsonl`).
- **The site is redesigned** after the sixth job, with other labels and another order (order and expense entry, 8 series): tokens per job go from 0 to 8,262, then back to 2,551 at the tenth; right in 80 of 80 (`results/repeat3.jsonl`).

### 4.4 In a real assistant

Claude Code, 8 purchase forms each, every form a new conversation that finds the data in files (`results/versus_playwright.jsonl`):

| | Aladdone | Playwright MCP |
|---|---|---|
| right in the end | 8 / 8 | 8 / 8 |
| right without a correction | 6 / 8 | 4 / 8 |
| tokens read per form | **140,426** | 605,029 |
| cost per form at list price | **$0.08** | $0.28 |

Most of this difference is there from the first form on, because one call fills in the whole form. It is not an effect of learning.

## 5. Limitations

- **A mistake nobody notices is learned like a success.** The program verifies that a value is in a field, not that it is true.
- Forms, files and user are invented, by the authors of the system; a series has ten forms and there are three series per condition. One local model and one Claude model were tried.
- All experiments are on web pages. Mac apps use the same memory and the same check of every value, but not the model: Cua Driver reports the controls of a window, Aladdone enters the values, reads them back and presses only what it is told to. That was tried with a practice form and Contacts, no numbers were taken.
- Web pages were tested on Linux and, without the model, on macOS, and only controls that can be told from the page's structure. All experiments above ran in the private browser; a shorter run in an ordinary open Chrome is in [experiments.md](experiments.md).
- The check for irreversible actions goes by words. A button with only a picture is not recognised, except while working by voice, where it is always asked about.
- Working by voice was tried with synthetic English speech on the practice site, not with people. In these tests the first action came 0.5 to 2.7 s after the end of a sentence, up to 11 s when the model was busy. On an overloaded computer the sound broke up and words were lost.
- It is not a general desktop agent: on 60 unseen desktop tasks its control loop solved 48%, OSWorld's Qwen agent 72% ([details](experiments.md#results)). Whether practice closes that gap was not measured.

## 6. Related work

**Learning reusable procedures.** Voyager [1] grows a library of code skills in Minecraft. Agent Workflow Memory [2] induces workflows from past web tasks and gives them to the model as guidance; ASI [3] and SkillWeaver [4] turn them into programs that the agent can call. These systems aim at solving more tasks. Aladdone aims at the cost and reliability of the *same* task: its unit is a single field, a model is not needed to induce or to choose a skill, and corrections by the user count as evidence.

**Record and replay.** Several tools replay a saved browser run without a model, see [comparison.md](comparison.md). They replay a whole sequence; here each field stands for itself.

1. G. Wang et al. *Voyager: An Open-Ended Embodied Agent with Large Language Models.* 2023. [arXiv:2305.16291](https://arxiv.org/abs/2305.16291)
2. Z. Z. Wang et al. *Agent Workflow Memory.* ICML 2025. [arXiv:2409.07429](https://arxiv.org/abs/2409.07429)
3. Z. Z. Wang et al. *Inducing Programmatic Skills for Agentic Tasks.* 2025. [arXiv:2504.06821](https://arxiv.org/abs/2504.06821)
4. B. Zheng et al. *SkillWeaver: Web Agents can Self-Improve by Discovering and Honing Skills.* 2025. [arXiv:2504.07079](https://arxiv.org/abs/2504.07079)

## 7. Reproducing the results

```bash
export LLM_API_KEY=...                    # an OpenAI-style service with Qwen3.8-27B, see the README
cd hand                                   # LIB: a folder with antd and react, see approval.py
python forms.py --lib LIB --first 401 --out forms.jsonl                          # 4.1, Aladdone with and without memory
python other.py --lib LIB --cli <cli.js of @playwright/mcp> --out other.jsonl    # 4.1, Playwright MCP 0.0.88
python talk.py  --lib LIB --first 41 --out talk.jsonl                            # 4.2; --change for 4.3
python real.py  --lib LIB --out real.jsonl                                       # 4.4, uses your Claude account
python ../docs/charts.py                                                         # the figures
```

Every run, also the bad ones, is in [`results/`](../results).
