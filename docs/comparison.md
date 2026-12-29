# Comparison: sources and details

Read on 27 December 2026. These projects change every day; if something is wrong or out of date, please open an issue. "Not found" means not in the documents named here.

| project | callable from a conversation | repeats without a model, memory, corrections | source |
|---|---|---|---|
| OpenAI Skydive | A session of its own in the ChatGPT desktop app. No way to call it from another conversation is documented; there are unofficial adapters. It can open chats in ChatGPT or Codex. | Settings offer custom instructions and "Reset Skydive's memory". Nothing about repeating without a model. Usage counts by time: after the allowance 50 credits a minute at default speed. | [help](https://help.openai.com/en/articles/20001745-using-skydive-on-mac-and-windows), [docs](https://learn.chatgpt.com/docs/features/skydive), [announcement](https://openai.com/index/meet-skydive/) |
| Codex Record & Replay | It is part of ChatGPT and Codex. | You demonstrate a workflow, it drafts a skill; the product "uses the skill as reusable context", so a model still does the work. macOS. | [docs](https://developers.openai.com/codex/record-and-replay) |
| Freefall | `freefall mcp` | `freefall replay` prints timings of a run, it does not repeat it. Asks before sending, deleting, paying or entering a password. | [README](https://github.com/walidboulanouar/freefall) |
| Opensky | Not found, neither in its README nor by searching its code. | `save workflow` and `learn workflow`: up to eight local commands with named inputs. What it learns from are its own actions, not typed values or coordinates. Asks before it sends, buys or deletes. | [commands](https://github.com/saadkamal/opensky/blob/main/docs/commands.md) |
| DeskDive | Six tools over MCP; `workflow_v1` takes up to 12 steps from the agent at once. | Not found. Risky steps wait for a local confirmation that MCP cannot give. | [README](https://github.com/lymvista/DeskDive) |
| MiniSkydive | MCP server and skill | "Computer memory" recalls what was on the screen by time. Repeating not found. | [README](https://github.com/MiG-NJU/MiniSkydive) |
| Munim | MCP server | `start_recording` and `stop_recording` write `replay.json`, "so a run that worked can be run again". `browser_fill` "says whether the field now holds exactly that text". Rules allow, ask or block per app or site. | [README](https://github.com/munimtechnologies/munim-computer-use) |
| Cua Driver (Aladdone uses it for Mac apps) | MCP over stdio | Actions report `confirmed`, `unverifiable` or `suspected_noop`. A recording is "evidence": "Before repeating any action, read the current window". | [tools](https://cua.ai/docs/cua-driver/reference/mcp-tools), [recording](https://github.com/trycua/cua/blob/main/libs/cua-driver/rust/Skills/cua-driver/RECORDING.md) |
| OpenSkydive (Mars-CRM-Agent) | MCP, and a task interface "with confirmation gates" | Repeating and learning not found. Linux is planned. | [README](https://github.com/Mars-CRM-Agent/OpenSkydive) |
| Shulu | MCP over stdio | "Work out a web task once, save it as a JSON recipe, then replay it in one call." Recipes marked as changing data do nothing without `confirm`. It does not repair a recipe when the site changes. | [README](https://github.com/sona-orbit/shulu), [site](https://sonaorbit.app/shulu/) |
| Cohand | command line and skills | "Approval prompts are off by default." Repeating and learning not found. | [npm](https://www.npmjs.com/package/cohand) |
| Playwright MCP | Yes; its README also points to a command line tool that needs fewer tokens. | Works on snapshots of the page that the agent reads. | [README](https://github.com/microsoft/playwright-mcp) |
| browser-use | `browser-use --mcp` and `--cli-mcp`, can use the Chrome you have open | Cached scripts are described for its cloud. | [README](https://github.com/browser-use/browser-use), [cloud docs](https://docs.browser-use.com/cloud/agent/cache-script) |
| workflow-use | Planned | Records once, replays with variables, falls back to browser-use. "Very early development". | [README](https://github.com/browser-use/workflow-use) |
| Skyvern | Yes | "Runs no longer generate new scripts"; a self-hosted server can replay one saved earlier and falls back to the agent; "the saved script isn't updated". | [docs](https://www.skyvern.com/docs/developers/features/code-caching) |
| Stagehand | A hosted MCP server | Version 3 has a local cache; version 4 caches on Browserbase's servers, on request, and advises against it for pages behind a login. | [v3](https://docs.stagehand.dev/v3/best-practices/caching), [v4](https://docs.stagehand.dev/v4/best-practices/caching) |

## What was measured, and what was not

- **Playwright MCP**: the same purchase forms with the same Claude Code (`results/versus_playwright.jsonl`), and ten in a row with the same local model (`results/forms_playwright.jsonl`), see the README and [how-it-works.md](how-it-works.md).
- **Opensky, DeskDive, OSWorld's Qwen agent**: 219 desktop tasks with the same local model, see [experiments.md](experiments.md). The versions were those of 26 December 2026.
- **Skydive**: never run by us. It needs macOS or Windows and a paid plan. The only common ground are three games of [Skydive-Arena](https://github.com/MiG-NJU/MiniSkydive/tree/main/skydive-arena), where the authors of MiniSkydive publish its scores. Our live loop with the local model is far behind:

| game (of 1,000) | Skydive, as published | MiniSkydive, as published | our loop, one or two runs |
|---|---|---|---|
| Cups | 768 | 355 | 252 to 292, no better than guessing |
| Penguin | 716 | 316 | 108 and 110 |
| Foley | 938 | 52 | 0 and 17 |

- **Munim, Cua Driver, OpenSkydive, Shulu, Cohand, Freefall, MiniSkydive, browser-use, Skyvern, Stagehand**: not run by us, documentation only. So nothing here says that this project needs fewer tokens than they do.

Measurements of Skydive or any of the others on repeated office forms would be very welcome.
