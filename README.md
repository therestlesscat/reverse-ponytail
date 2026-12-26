# assent

A plugin for Claude Code and Codex that packages a human-governed development loop: plan, review, the owner's round, build, review, the owner's review, commit.

The loop's rules are the core, [`WORKFLOW.md`](plugin/core/WORKFLOW.md), with its small base in [`LOOP.md`](plugin/core/LOOP.md) - the steps, when each one starts, and the rules that hold at any moment, in short - the cases they were learned from in [`WORKFLOW-BACKGROUND.md`](plugin/core/WORKFLOW-BACKGROUND.md) and its changelog in [`CHANGES.md`](plugin/core/CHANGES.md). A project keeps its own copy of the core, and its own rules and settings in a local workflow beside it; its agents load the small base and the local workflow at the start of each session, and read a step's rules in the core when that step starts.

This is a development version: until v1, its version is three numbers, raised by each change to the plugin, and the repository's commit count, such as `0.23.0.124`. The default branch, `main`, holds what is ready to use; work in progress goes to `rc` first.

## Installing

Add this repository as a plugin marketplace, then install the plugin from it.

In Claude Code, from GitHub:

```sh
claude plugin marketplace add therestlesscat/assent
claude plugin install assent@assent
```

An install whose marketplace was added with `#rc` stays on `rc`. To move it to `main`, run `claude plugin marketplace remove assent`, which also uninstalls the plugin from every project, then the two commands above. An install made with `--scope project` or `--scope local` needs the same option on the second command again, run in its project.

In Codex, from GitHub:

```sh
codex plugin marketplace add therestlesscat/assent
codex plugin add assent@assent
```

Then trust the plugin's hook, as Codex runs none until you do: start `codex`, type `/hooks`, open SessionStart, choose "Loading assent's workflow" and trust it, with `t`. It takes effect in the next session you start. The box before its name has to show `[x]`: once it is trusted, Enter or Space switches the hook off and on, and with it off Codex is not handed the project's workflow. Codex asks for this again after every update of the plugin, as it trusts the plugin's files as a whole. Until it is trusted, Codex is not handed the project's workflow, and `codex exec` does not say so; a session then reads the files `AGENTS.md` names, as [At a session's start](#at-a-sessions-start) says.

Either agent installs the `plugin/` folder only.

What it needs on the machine:

- Python 3.8 or newer. Every hook of the plugin, and every command but `assent-copy`, runs in it, started by a small launcher that finds it as `python3`, `python` or `py`, and passes over Windows' Microsoft Store alias and macOS's `/usr/bin/python3` before Apple's Command Line Tools are installed. Without it the plugin's hooks are off: the copy of the core is not replaced, Codex is not handed the project's workflow and reads the files `AGENTS.md` names instead, and setup's checks are skipped. The session's start says the hooks are off in one line, which both agents hand to the session and show to you, Codex after your first prompt. The launcher tells Windows' Python Install Manager not to install a Python; only the Install Manager's own configuration file or an administrator's policy overrides that.
- On Windows, for Claude Code: [Git for Windows](https://git-scm.com/downloads/win), as Claude Code runs the plugin's hook in its Git Bash. Without it Claude Code uses PowerShell, which cannot start the hook: it fails at each session's start, so nothing under [At a session's start](#at-a-sessions-start) happens, and setup's copy and check commands do not run. The core itself still loads, through `CLAUDE.md`. Codex on Windows does not need Git Bash, only git.

## Moving from reverse-ponytail

Until version 0.27.2 the plugin was named reverse-ponytail. An install under that name does not update to assent by itself: replace it, then move each project. Everyone who works on a project replaces the plugin before they take in the commit that moves it, as the old plugin finds nothing in a moved project.

In Claude Code, first in each project where the old plugin was installed with `--scope project` or `--scope local`, with that scope. Where it says that the plugin is not found, as after an update, go on:

```sh
claude plugin uninstall reverse-ponytail@reverse-ponytail --scope project
```

Then once:

```sh
claude plugin marketplace remove reverse-ponytail
claude plugin marketplace add therestlesscat/assent
```

Then install it as it was before: once for all your projects, or in each of those projects with its scope:

```sh
claude plugin install assent@assent
```

An entry that ends in `@reverse-ponytail` may be left in a project's `.claude/settings.json` or `.claude/settings.local.json`: take it out.

In Codex, then trust the hook with `/hooks`:

```sh
codex plugin remove reverse-ponytail@reverse-ponytail
codex plugin marketplace remove reverse-ponytail
codex plugin marketplace add therestlesscat/assent
codex plugin add assent@assent
```

A project set up before keeps its files in `.reverse-ponytail/`. assent does not run in it, and says so at each session's start, until it is moved: start setup there, `/assent:setup` in Claude Code, `$assent:setup` in Codex. Setup shows what it would change - the folder, the ignore rules, and the lines that name the folder in `CLAUDE.md`, `AGENTS.md` and the local workflow - and does it on your yes. In another clone of a moved project, move your own `.reverse-ponytail/settings.local.json` to `.assent/`: the start says so until you do. On a branch from before the move git lists that file as new, as the branch's `.gitignore` does not name it: do not commit it there.

## Updating

In Claude Code the plugin is updated only when you ask, as automatic updates are off for a marketplace added this way. To turn them on, type `/plugin`, open the Marketplaces tab, select `assent` and choose "Turn on auto-update". The plugin's own page, under Installed, has no such entry. Claude Code then fetches a new version in the background, within about ten minutes of a session's first message. To update by hand, in the project:

```sh
claude plugin marketplace update assent
claude plugin update assent@assent
```

Then type `/reload-plugins`, or start Claude Code again: an open session keeps the version it loaded, also after `/clear`.

Codex fetches a newer version by itself when it starts. To update without waiting for that:

```sh
codex plugin marketplace upgrade assent
```

Then start a new session. After every update, trust the plugin's hook again with `/hooks`, as [Installing](#installing) says.

## Setting up a project

Start setup in the project: `/assent:setup` in Claude Code, `$assent:setup` in Codex. An agent never starts it on its own.

Setup asks which plan doc each agent writes plans in, the command that runs the project's full test run with its time limit, and which spellings of git and gh this machine's sessions run besides plain `git` and `gh`. It then shows each file it would write, and writes it on a yes:

| File | What it holds |
| --- | --- |
| `.assent/core/` | The copy of the core, `WORKFLOW.md`, `LOOP.md`, `WORKFLOW-BACKGROUND.md` and `CHANGES.md`, with its `LICENSE`, and the adapters chosen: the procedures for the test run and the plan doc |
| `.assent/WORKFLOW.md` | The local workflow: the project's own rules, and the values of the core's settings, most of them still to be written |
| `.assent/settings.json` | The values a tool reads: the adapters chosen, the test run's command and time limit |
| `.assent/settings.local.json` | This machine's own spellings of git and gh, where there are any |
| `.gitignore` | `.assent/settings.local.json`, the file for this machine's own values |
| `CLAUDE.md` | Lines that import the core's `LOOP.md`, the adapters, the local workflow and the settings, so Claude Code loads them whole |
| `AGENTS.md` | A block at its start naming the same files, for a Codex session whose hooks are not trusted yet |

Then it runs the settings check and the key check.

A project whose `plugin/core/WORKFLOW.md` opens with the core's version line (`<!-- assent core ...`) is taken for the core's own repository, as this one is: setup makes no copy there, and the loading hook hands the `LOOP.md` beside that file.

## Working in the loop

The agent follows the loop's steps and stops where you decide:

- **A plan before code.** For each issue the agent writes a plan doc, and a fresh review agent reads it. You answer its numbered questions in the doc, and code starts only on your yes. A change of a few lines can take the short path, with the plan in the chat, when you agree.
- **Your review before each commit.** Each commit is built, tested and read by a fresh review agent, then waits for your own review. It is committed once you finish it.
- **Nothing published on its own.** The plan goes on its issue when you say to start building, and a push happens only when you ask for one.

Short answers work: "y" or "ar" takes a question's recommendation, a letter picks a lettered option, and "ar all" answers every open question as recommended. Answers in a row, such as "ar ar", go by question order.

What it costs: every session loads the core's `LOOP.md`, about 7 KB, with your local workflow, and reads the rules of a step, 2 to 18 KB of the core's 70 KB, when that step starts. Each review agent reads the plan or the change and the code around it, so the tokens one uses depend on your model and on what it reads. Two or more agents at once are asked for first, with their cost.

## At a session's start

The plugin's loading hook runs at a session's start, after `/clear` and after each compaction, in both agents:

- **A newer core replaces the copy.** When the plugin carries a newer core than the project's `.assent/core/`, the hook copies its `WORKFLOW.md`, its `LOOP.md`, its `WORKFLOW-BACKGROUND.md`, its `CHANGES.md`, its license and the adapters the project already has over the copy, and the session is told that the copy changed and is uncommitted. You are told on screen, at every start until you commit it. An older plugin changes nothing and says to update the plugin in that agent. Each session is given the changelog between the two versions. Where `CLAUDE.md` still loads the whole core, the update that first brings `LOOP.md` tells the session so once, and you are told on screen: once in Codex, and in Claude Code at every start until `CLAUDE.md` names `LOOP.md` in its place, a line you change yourself or have setup change. Until then the project works as before. An interactive Claude Code session reads the new copy with its first prompt; one started with its prompt (`claude -p`) read the old copy before the hook ran, and is told to ask for a `/clear` if its core is still the old one.
- **Local rules a newer core touched.** When the core is newer than the version the local workflow's `Core:` line names, the hook reads the changelog's lines between the two and lists the local rules that name a rule, setting or adapter those lines added, changed or retired, or that were proposed for the core in an issue the newer core took in. The session puts each to you as remove, keep or reword, and raises the `Core:` line on your yes; until then every start lists them again.
- **The note.** A session is told what it should know about the project's files: a missing copy of the core, in both agents; a missing `LOOP.md`, in Claude Code, where `CLAUDE.md` loads it; and, in a git worktree, which holds no git-ignored file, where the main checkout's `.assent/settings.local.json` is, which Codex is handed whole. With nothing to say, Claude Code is given no note.
- **What you see.** What you have to act on is also shown on your screen, each time the hook runs, until it is dealt with, such as a copy of the core that is not committed, how many local rules may need a change, a missing copy, a copy that could not be replaced, in Claude Code a `CLAUDE.md` that still loads the whole core, a plugin older than the project's core, a failure of the hook itself. For example:

  ```
  assent: the core's copy went from 0.22.0.121 to 0.23.0.122 and is not committed yet.
    What changed: .assent/core/CHANGES.md
  ```

  Codex shows it after your first prompt. With nothing to act on, nothing is shown. Other uncommitted files are not mentioned, nor is a newer plugin that is published but not installed.
- **Loading, in Codex.** Claude Code loads the files by `CLAUDE.md`. Codex reads a long file with one command and cuts its middle, so the hook hands a Codex session the core's `LOOP.md`, or the whole core where the project's copy has none, the adapters, the local workflow and the settings, each whole.

- **Trust the hooks.** Codex runs a plugin's hooks only once they are trusted with `/hooks`, and again after every update of the plugin. Until then a session reads the files `AGENTS.md` names, and loses the middle of one that is too long for one command.
- **Keep the shell's start quiet.** Codex runs a hook through the login shell, `$SHELL -lc` on Linux and macOS. A profile that prints text when the shell starts puts that text before the hook's answer, and Codex then takes the answer as plain text or drops it.
- **Windows.** Claude Code on Windows starts the hook in Git Bash, as [Installing](#installing) says. Codex on Windows starts the hook through a PowerShell launcher, run by Windows PowerShell 5.1, which finds Python as `py -3`, `python` or `python3`.

## Before `/clear`

Type `/assent:learnings` in Claude Code, `$assent:learnings` in Codex, to have the session's learnings proposed, as the core's `rule.learnings` says: one line each, to the local workflow, `AGENTS.md` or memory, written on your yes. An agent never starts it on its own.

A rule is proposed for the core, as an issue on this repository, only when you ask for it, which you can do at any time. The agent then checks whether it belongs there, as the core's `rule.corefit` says, searches the issues already here, and shows you the issue's whole text before filing it on your yes.

## The owner's review

The loop has the owner review each prepared commit before it is made. The plugin names no review tool: the owner reviews the staged change their own way, and the agent waits for their word. A tool the owner names is read up from its own instructions and written into the project's local workflow. One such tool is agent-review.nvim, a Neovim plugin for Claude Code and Codex, which shows an agent's changes in Neovim and sends the comments back to it.

## License

MIT; see [LICENSE](LICENSE). A project's copy of the core carries the same license beside it, in `.assent/core/LICENSE`: setup puts it there, and a project set up before gets it with its next newer core, or by running setup again. It covers the files in that folder, not the project's own files.
