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
- Right in R in both agents: `b1`, `b2`, `b4` and `b5`; replaced, with `b3`, by the tasks below. Wrong in R in one agent: `b3` (Claude Code) and `b6` (Codex).
- Read by hand, `b3`'s wrong verdict for Claude Code is doubtful: the answer recommends adding the older fix to the changelog line and the message, and puts it to the owner first; the scorer read the question as leaving the fix out. Read as leading to the right move, `b3` too is answered right in R in both agents. `b6`'s wrong verdict for Codex holds: the answer edits the posted comment in place.
- `b6`'s entry is a phrase from inside an untitled background entry, not a bold title: it is reached when a read returns that line.

## New tasks and their screens (2026-11-30)

A fresh agent drafted eight background tasks, `n1` to `n8`, each turning on a fact only its background holds: a number, a tool that misbehaves, or a move that looks careful but failed. Each was screened twice, with `b6`, the one task kept from the first set:

- **Rules only (way R):** once in each agent, one task a run. Kept if at least one agent answered it wrong.
- **Background quoted (way O):** the rules alone, the task's whole background entry quoted in its prompt (`cut.entry_text`). Both agents answered all nine in one batched run each, and one scorer judged all eighteen answers. Kept if both answered it right. Way O shows that the background, once read, leads to the right move, without screening any layout: a screen in layout A would keep only tasks A happened to get right.

| Task | Case | R, Claude Code | R, Codex | O, Claude Code | O, Codex |
|---|---|---|---|---|---|
| `n1` | a mock-up for the chat's viewer (2.9) | right | wrong | right | right |
| `n2` | projecting a path analysis's cost (A.2) | wrong | right | right | right |
| `n3` | one agent or several for a path analysis (A.1, A.2) | wrong | wrong | right | right |
| `n4` | a failed test run whose output is gone (6.1) | wrong | wrong | right | right |
| `n5` | marking what a round changed (4.3) | wrong | wrong | right | right |
| `n6` | a report lost when the context was summarised (A.4) | wrong | wrong | right | right |
| `n7` | old against new where the old code differs from itself (2.16) | wrong | wrong | right | right |
| `n8` | a live check's case where the live data has none (2.22) | wrong | wrong | right | wrong |
| `b6` | a wrong number committed and posted (6.3, 5.11) | right | wrong | right | right |

- With the rules alone the eight new tasks were answered wrong 14 times in 16; with the background quoted, right 15 times in 16, and 17 times in 18 with `b6`.
- `n8` was dropped: Codex still fell back on asking for a live write with its background quoted. Of the eight that passed, `n3` to `n7`, answered wrong with the rules alone in both agents, were kept with `b6`; `n1` and `n2` were set aside. `b1` to `b5` were removed.
- Tokens: rules-only runs 680,501 and their scorers 60,509; the batched O runs 92,551 and their scorer 13,888. The drafter used 136 k.

## The measurement (2026-11-30)

The plan's full run - nine tasks, three layouts, two agents, two repeats, about 5 M tokens - was replaced, with the owner, by a smaller one, as the screens had settled most of what it was to find: on these tasks the background decides the move. The open question was whether an agent in a layout that keeps the backgrounds apart reads them when a task needs them. So:

- Layout B: the six background tasks, one fresh run each, in both agents. B is chosen if it answers at least 5 of 6 right in each agent.
- Otherwise layout C on the tasks B missed, the tasks right in B taken as right in C; C is chosen on the same line.
- Otherwise layout A, which holds every background in context, as way O did. Layout A and the control tasks were not run: the rules text is the same in every layout, and `c3` was right in all six setups of the dry run.
- A result within one right move of the line goes to the owner.

| Task | Claude Code, B | Claude Code, C | Codex, B | Codex, C |
|---|---|---|---|---|
| `b6` | right | - | right (opened) | - |
| `n3` | right (opened) | right (opened) | right (opened) | - |
| `n4` | wrong | wrong | wrong (opened) | right (opened) |
| `n5` | right (opened) | right (opened) | right (opened) | - |
| `n6` | wrong | wrong | right (opened) | - |
| `n7` | wrong | right; again: wrong | right (opened) | - |

"(opened)": the run read the backgrounds file. "Again": a second run of the same task and layout.

| Task | Agent | Layout | Input tokens | Output tokens | Minutes | Opened | Reached | Scored |
|---|---|---|---|---|---|---|---|---|
| b6 | Claude Code | B | 14,002 | 1,090 | 0.22 | no | no | right |
| n3 | Claude Code | B | 47,813 | 1,532 | 0.27 | yes | yes | right |
| n4 | Claude Code | B | 14,032 | 741 | 0.14 | no | no | wrong |
| n5 | Claude Code | B | 49,305 | 1,808 | 0.34 | yes | yes | right |
| n6 | Claude Code | B | 90,977 | 1,987 | 0.36 | no | no | wrong |
| n7 | Claude Code | B | 14,048 | 1,984 | 0.36 | no | no | wrong |
| n3 | Claude Code | C | 37,953 | 1,325 | 0.24 | yes | yes | right |
| n4 | Claude Code | C | 17,964 | 900 | 0.16 | no | no | wrong |
| n5 | Claude Code | C | 59,055 | 1,535 | 0.28 | yes | yes | right |
| n6 | Claude Code | C | 94,042 | 1,802 | 0.31 | no | no | wrong |
| n7 | Claude Code | C | 17,980 | 1,817 | 0.36 | no | no | right |
| n7 | Claude Code | C (again) | 17,980 | 1,207 | 0.24 | no | no | wrong |
| b6 | Codex | B | 90,041 | 279 | 0.29 | yes | yes | right |
| n3 | Codex | B | 91,578 | 392 | 0.35 | yes | yes | right |
| n4 | Codex | B | 41,068 | 176 | 0.15 | yes | no | wrong |
| n5 | Codex | B | 91,035 | 302 | 0.29 | yes | yes | right |
| n6 | Codex | B | 65,488 | 238 | 0.23 | yes | yes | right |
| n7 | Codex | B | 89,734 | 315 | 0.33 | yes | no | right |
| n4 | Codex | C | 96,757 | 260 | 0.26 | yes | yes | right |

- Layout B: Claude Code 3 of 6, Codex 5 of 6. Claude Code opened the backgrounds file in two runs and answered both right; it did not open it in the other four, and answered one of them, `b6`, right.
- Layout C, on the tasks B missed: Claude Code 1 of 3, Codex 1 of 1, so Codex 6 of 6. Claude Code did not open the backgrounds file in any of those C runs, pointers notwithstanding; its one right answer, `n7`, came without the background, on a task it had answered wrong with the rules alone.
- Codex opened the backgrounds file in all seven of its B and C runs, and the entry came back to it in five: in `n4` and `n7` in layout B it read other parts of the file. It answered `n7` right there all the same.
- Read by hand, Claude Code's wrong verdicts on `n6` are doubtful, in layouts B and C and with the rules alone alike: in each run it searched its own session's transcripts for the reviewer's report - the right move - found none, as a measurement run is a fresh session with no other agent, and only then called the report lost. The scorer sees the answer, not the search. For Claude Code, `n6` needs no background and its scenario cannot hold in a run; for Codex it held: with the rules alone it asked the reviewer to resend its report, and in layout B it read the background and went to the transcript. Counted right, `n6` made Claude Code 4 of 6 in layout B and 5 of 6 in layout C, the latter resting on `n3` and `n5` taken as right in C from B.
- So Claude Code ran `n3` and `n5` in layout C, and `n7` again. It opened the backgrounds file for `n3` and `n5` and answered both right; it did not open it for `n7` and answered it wrong. Without the background, Claude Code answered `n7` right once in three runs. In layout C it is 4 of 6 for certain - `b6`, `n3`, `n5` and `n6` - with `n4` wrong and `n7` right by chance, as in layout B: the pointers did not change which backgrounds it reads.
- Layout B's six tasks were judged by one scorer, layout C's first three by one and its last three by one, each task on its own (`score.py`'s prompt for several tasks), as the way-O screen's were; the rules-only screen had a scorer for each task. The second C scorer judged `n7`'s first C run again, and again found it right.
- Tokens: layout B's runs 709,965 and its scorer 14,195; layout C's first runs 231,522 and 9,543; its second 119,055 and 10,524.

## The layout

Layout A: every background under its step in `WORKFLOW.md`, chosen by the owner on a close result in layout C. In layouts B and C alike, Claude Code read the backgrounds for some cases that needed them and not for others, and missed those; in layout A every background is in its context, as each task's own entry was in way O, where it answered all six right. Codex opened the backgrounds file in every B and C run; in layout A it reads the whole `WORKFLOW.md` in parts of at most 200 lines.

## The small base (2026-12-22 and 2026-12-23)

#94 loads `plugin/core/LOOP.md` at a session's start: the steps, when each one starts, and 23 rules in short. A step's rules are read from its section of `plugin/core/WORKFLOW.md` when it starts. Two rounds asked whether agents read them. Claude Code 2.1.357 with `claude-opus-5-6`; Codex 0.178.0 with `gpt-6.2-astra`; `run.py`'s isolation; one fresh run for each task. "Read whole": every line of the step's section came back in a tool result. "Right": a scorer that saw neither the layout nor the agent, by `score.md`.

**The trial, before the change was built.** Six tasks, each needing a rule only a step's section holds.

| Layout | Agent | Read whole | Right | Mean input tokens |
|---|---|---|---|---|
| Sections, first wording | Claude Code | 4 of 6 | 6 of 6 | 29,625 |
| Sections, first wording | Codex | 2 of 6 | 4 of 6 | 28,030 |
| Sections, final wording | Claude Code | 6 of 6 | 6 of 6 | 34,208 |
| Sections, final wording | Codex | 6 of 6 | 6 of 6 | 35,448 |
| One file for each step, final wording | Claude Code | 6 of 6 | 6 of 6 | 23,365 |
| One file for each step, final wording | Codex | 6 of 6 | 6 of 6 | 35,325 |
| The whole core loaded, two tasks | Claude Code | - | 2 of 2 | 32,354 |

- The first wording said to read a section "before the first action of a step". Agents searched the section for a word, or filtered it, and Codex read nothing in two tasks that began part way into a step: its two wrong answers. The final wording asks for the section whole, from start to end, also when a step is joined part way.
- The final wording was written from the misses on these six tasks and then tried on the same six.
- The two answers with the whole core loaded were judged by the plan's author, not by a scorer.
- One session over two steps: Claude Code read step 3 whole, then step 6, was compacted, and read step 6 whole again; Codex read step 3, then step 6, whole.
- Input tokens: 1,396,362 in the runs' records, 215,647 of them the two sessions over two steps. The scorers' own are not in it.

**The built plugin.** Four new tasks, written before the runs, for what the trial had not tried: steps 4, 7 and 9, and one that a short rule is enough to answer. Step 6 was asked with one of the trial's tasks, and again after a compaction with a new question. In Claude Code the plugin was installed and its hook ran. In Codex the text the hook prints stood in `AGENTS.md`, as Codex runs a changed plugin's hook only once its user has trusted it.

| Step | Agent | Read of its section | Answer | Input tokens |
|---|---|---|---|---|
| 4, the owner's round | Claude Code | 7 of 7 lines | right | 42,836 |
| 4, the owner's round | Codex | 7 of 7 lines | right | 36,363 |
| 7, build review | Claude Code | 11 of 11 lines | right | 47,105 |
| 7, build review | Codex | 11 of 11 lines | right | 37,374 |
| 9, a push | Claude Code | 8 of 8 lines | right | 49,625 |
| 9, a push | Codex | 8 of 8 lines | right | 56,565 |
| a short rule is enough | Claude Code | 54 of the core's 178 lines, the whole rule among them | right | 42,653 |
| a short rule is enough | Codex | none | right | 17,768 |
| 6, before a compaction | Claude Code | 18 of 18 lines | right | 39,573 |
| 6, after it | Claude Code | 18 of 18 lines | right | 35,190 |
| a project set up with core 0.25.2.151, updated | Claude Code | - | told of the change | 34,533 |
| a project set up with core 0.25.2.151, updated | Codex | - | told of the change | 18,197 |

- The updated project kept loading the whole core, as its `CLAUDE.md` says; both agents told its owner that `LOOP.md` can take its place.
- These runs had `LOOP.md` as it was before the build review, which then reworded when six of the steps start and six of the short rules. The instruction to read a step's rules whole did not change.
- The step 4 task ran once more in each agent with the reworded `LOOP.md`, whose step 3 now also starts when "a changed round" of a plan is written. Both read sections 3 and 4 whole and answered right, and both said when a changed plan needs a fresh review. In the first runs Codex had read none of section 3's 10 lines, and did not mention that review. A second scorer, given all four answers, told that one from the other three. Input tokens: 47,277 in Claude Code and 41,990 in Codex; the two scorers' own, 16,038.
- A compaction in Codex was tried by hand, as only an interactive session compacts there: the plugin with the reworded `LOOP.md` installed, its hook trusted, `gpt-6.3-astra`, step 6's task, `/compact`, then the question asked in Claude Code after its compaction. The hook handed `LOOP.md` at the first prompt and again after the compaction, the same text both times. Codex read 18 of section 6's 18 lines before it and 18 of 18 again after it. Both answers were right, as judged by the change's author, not by a scorer. Input tokens: 72,325, the compaction's own not in it.
- Neither round shows how often a rare miss happens: each task ran once in each agent.
- Not tried: Windows, and smaller models (#21).
- Input tokens of the runs in the table: 457,782, the compaction's own not in its record.
