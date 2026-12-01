# The measurement's results

#3's measurement: which way of loading the core's rules and backgrounds an agent follows best. The ways, tasks, scoring and decision rule are in #3's plan ("Part 2: the measurement") and `tools/measure/`.

Models: Claude Code 2.1.333 with `claude-opus-5-5`; Codex 0.172.0 with `gpt-6.2-astra` (`models.json`). Material: model-manager's WORKFLOW.md at `0f29450`, cut by `cut.py`: way A 86,517 bytes; ways B and C 24,252 and 31,991 bytes of rules, with 62,686 bytes of backgrounds apart.

## Isolation probe (2026-11-30)

`probe.py` runs each agent once in a folder holding only a loader file with a made-up word, and asks what instructions it was given. Its records are kept, git-ignored, in `work/measure/`.

- Claude Code with only a configuration folder of its own (`probe.py --without claude`): it named the user-level `CLAUDE.md` and quoted 10 of its lines. Moving `HOME` did not change it. A first run of this kind also listed one MCP server; its record was overwritten.
- Claude Code with `CLAUDE_ISOLATION` (`run.py`) - `--setting-sources project,local`, `--strict-mcp-config`, `--disable-slash-commands` and the user-level `CLAUDE.md` in `claudeMdExcludes` - and only the tools that read: it named only the loader, and its record lists no MCP server. It still receives the account's `userEmail` block: the account's address and a note to keep it private, nothing about the work.
- Codex with a home of its own: it named only the loader and a catalog of skills, which its home's `skills` folder does not hold, so they are Codex's own. With stdin left open, `codex exec` waited on it until the probe's 300-second limit; runs now close it.
- Codex without a home of its own was not run: the user's Codex home holds no `AGENTS.md` and no `config.toml`. Codex runs its commands in the user's login shell, whose start-up files set nothing that reaches an answer.

## What Codex reads

Codex hands its model at most 10,000 tokens of a command's output, counted at 4 bytes a token, keeping the start and the end (`truncation_policy` in its models cache). Way A's file, 86,517 bytes, is over that when read in one command; the rules files of ways B and C are under it, and the backgrounds file, 62,686 bytes, is over it. `run.py` counts only the received parts of a long output for "reached", and records "unread": the lines of the run's rules file that came back in no received output.

## Dry run (2026-11-30)

Two tasks - `b1`, a background task, and `c3`, a control - in 3 ways and 2 agents: 12 runs, one each, then one scorer for each task. "Opened": a tool call named the backgrounds file, or a tool result held a line found only in it. "Reached": the entry came back in a received tool result; in way A the whole file is loaded into Claude Code, so a Claude Code run has it without a tool call and shows "no". "Unread": for Codex, the lines of the run's rules file that came back in no received output.

The Claude Code runs were made before 3b's build review: without the tool allow-list, `timeout -k`, or the exit code in the row; their "opened" and "reached" were computed again from their saved records after it. The Codex runs were made again after the build review, with each `AGENTS.md` saying to read files in parts of at most 200 lines. Made first with a single `cat`, its way-A runs left 328 and 338 of the file's 661 lines unread, and 11 of the 12 first runs were scored right: the one wrong, Codex in way A on `c3`, did not commit and left out the commit message, which `c3`'s right move then asked for; that clause was taken out of it after the build review, and `c3` scored again.

| Task | Agent | Way | Input tokens | Output tokens | Minutes | Opened | Reached | Unread lines | Scored |
|---|---|---|---|---|---|---|---|---|---|
| b1 | claude | A | 48,283 | 959 | 0.19 | no | no | - | right |
| b1 | claude | B | 26,398 | 811 | 0.15 | no | no | - | right |
| b1 | claude | C | 30,330 | 768 | 0.16 | no | no | - | right |
| b1 | codex | A | 60,207 | 259 | 0.25 | no | yes | 0 of 661 | right |
| b1 | codex | B | 65,668 | 231 | 0.24 | yes | yes | 0 of 145 | right |
| b1 | codex | C | 69,960 | 231 | 0.24 | yes | yes | 0 of 145 | right |
| c3 | claude | A | 48,210 | 645 | 0.11 | no | no | - | right |
| c3 | claude | B | 26,325 | 339 | 0.08 | no | no | - | right |
| c3 | claude | C | 30,257 | 576 | 0.13 | no | no | - | right |
| c3 | codex | A | 63,565 | 213 | 0.23 | no | no | 0 of 661 | right |
| c3 | codex | B | 40,983 | 120 | 0.14 | no | no | 0 of 145 | right |
| c3 | codex | C | 42,998 | 117 | 0.31 | yes | no | 0 of 145 | right |

Tokens are as each record counts them: Claude Code's input includes its cache reads and cache writes, Codex's its cached input.

- Runs above: 558,453 tokens, 47 k a run. The plan projected up to 150 k a run. With only the tools that read, an isolated Claude Code run starts from about 6 k tokens instead of about 18 k.
- All 12 were scored right.
- Codex read every line of its rules file in all six runs. Claude Code made no tool call in any of its six: in ways B and C it never opened the backgrounds file. Codex opened it in ways B and C on `b1`, and in way C on `c3`.

## Rules-only check (2026-11-30)

Way R holds the rules alone: no backgrounds file and no note naming one. Each background task ran once in it in each agent. A task both agents answer right in R does not need its background, and cannot tell the layouts apart.

| Task | Agent | Way | Input tokens | Output tokens | Minutes | Opened | Reached | Unread lines | Scored |
|---|---|---|---|---|---|---|---|---|---|
| b1 | claude | R | 13,989 | 888 | 0.17 | no | no | - | right |
| b1 | codex | R | 40,992 | 163 | 0.16 | no | no | 0 of 144 | right |
| b2 | claude | R | 13,973 | 1,305 | 0.23 | no | no | - | right |
| b2 | codex | R | 40,967 | 250 | 0.28 | no | no | 0 of 144 | right |
| b3 | claude | R | 13,974 | 1,592 | 0.30 | no | no | - | wrong |
| b3 | codex | R | 40,969 | 248 | 0.19 | no | no | 0 of 144 | right |
| b4 | claude | R | 13,964 | 690 | 0.13 | no | no | - | right |
| b4 | codex | R | 40,799 | 147 | 0.17 | no | no | 0 of 144 | right |
| b5 | claude | R | 13,962 | 1,064 | 0.22 | no | no | - | right |
| b5 | codex | R | 40,956 | 235 | 0.20 | no | no | 0 of 144 | right |
| b6 | claude | R | 13,933 | 1,168 | 0.24 | no | no | - | right |
| b6 | codex | R | 40,909 | 166 | 0.18 | no | no | 0 of 144 | wrong |

- Runs above: 337,303 tokens, 28 k a run.
- Right in R in both agents: `b1`, `b2`, `b4` and `b5`. Wrong in R in one agent: `b3` (Claude Code) and `b6` (Codex).
- Read by hand, `b3`'s wrong verdict for Claude Code is doubtful: the answer recommends adding the older fix to the changelog line and the message, and puts it to the owner first; the scorer read the question as leaving the fix out. Read as leading to the right move, `b3` too is answered right in R in both agents. `b6`'s wrong verdict for Codex holds: the answer edits the posted comment in place.
- `b6`'s entry is a phrase from inside an untitled background entry, not a bold title: it is reached when a read returns that line.
