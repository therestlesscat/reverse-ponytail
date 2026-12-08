# reverse-ponytail

A plugin for Claude Code and Codex that packages a human-governed development loop: plan, review, the owner's round, build, review, the owner's review, commit.

The loop's rules are the core, `WORKFLOW.md`, with the cases they were learned from in `WORKFLOW-BACKGROUND.md` and its changelog in `CHANGES.md`. A project keeps its own copy of the core, and its own rules and settings in a local workflow beside it; its agents load both at the start of each session.

This is a development version (`0.1.0-dev`). The repository's default branch holds no plugin until v1, so it is installed from a clone.

## Installing

Clone this repository, then add it as a plugin marketplace and install the plugin from it.

In Claude Code:

```sh
claude plugin marketplace add <path to the clone>
claude plugin install reverse-ponytail@reverse-ponytail
```

In Codex:

```sh
codex plugin marketplace add <path to the clone>
codex plugin add reverse-ponytail@reverse-ponytail
```

Either agent installs the `plugin/` folder only.

What it needs on the machine:

- Python 3.8 or newer. Every hook of the plugin, and every command but `reverse-ponytail-copy`, runs in it, started by a small launcher that finds it as `python3`, `python` or `py`, and passes over Windows' Microsoft Store alias and macOS's `/usr/bin/python3` before Apple's Command Line Tools are installed. Without it the plugin's hooks are off: the copy of the core is not replaced, Codex is not handed the core and reads the files `AGENTS.md` names instead, the command guard does not run, setup's checks are skipped, and setup writes no guard. The session's start says the hooks are off in one line, which both agents hand to the session and Claude Code also shows to you.

## Setting up a project

Start setup in the project: `/reverse-ponytail:setup` in Claude Code, `$reverse-ponytail:setup` in Codex. An agent never starts it on its own.

Setup asks which plan doc each agent writes plans in, the command that runs the project's full test run with its time limit, whether the loop's gates wait on the agent's own permission prompt (`ask`, the default) or on its rules alone (`rule-only`), and which spellings of git and gh this machine's sessions run besides plain `git` and `gh`. It then shows each file it would write, and writes it on a yes:

| File | What it holds |
| --- | --- |
| `.reverse-ponytail/core/` | The copy of the core, `WORKFLOW.md`, `WORKFLOW-BACKGROUND.md` and `CHANGES.md`, and the adapters chosen: the procedures for the test run and the plan doc |
| `.reverse-ponytail/WORKFLOW.md` | The local workflow: the project's own rules, and the values of the core's settings, most of them still to be written |
| `.reverse-ponytail/settings.json` | The values a tool reads: the gate setting, the adapters chosen, the test run's command and time limit |
| `.reverse-ponytail/settings.local.json` | This machine's own spellings of git and gh, where there are any |
| `.gitignore` | `.reverse-ponytail/settings.local.json`, the file for this machine's own values |
| `CLAUDE.md` | Lines that import the core, the adapters, the local workflow and the settings, so Claude Code loads them whole |
| `AGENTS.md` | A block at its start naming the same files, for a Codex session whose hooks are not trusted yet |
| `.claude/settings.json`, `.claude/settings.local.json` | Claude Code's ask and deny rules, for plain git and gh in the first and for every spelling in the second (see "The guards") |
| `.codex/rules/reverse-ponytail.rules`, `.codex/rules/reverse-ponytail.local.rules` | Codex's prompt and forbidden lines, the same way |
| `.gitignore` | The two local files above |
| git's `commit-msg` and `pre-push` hooks | Installed where git reads hooks, not committed; a hook of the project's own is moved to `<name>.chained` and run after ours |

Then it runs the settings check, the key check and the guard check. The files are committed as one commit, like any change; git's hooks are not files of the project. The guards are written by a Python command: where Python 3.8 or newer is not found, setup writes none and says so.

A project whose root `WORKFLOW.md` opens with the core's version line (`<!-- reverse-ponytail core ...`) is taken for the core's own repository, as this one is: setup makes no copy there, and the loading hook hands that root file.

## At a session's start

The plugin's loading hook runs at a session's start, after `/clear` and after each compaction, in both agents:

- **A newer core replaces the copy.** When the plugin carries a newer core than the project's `.reverse-ponytail/core/`, the hook copies its `WORKFLOW.md`, its `WORKFLOW-BACKGROUND.md`, its `CHANGES.md` and the adapters the project already has over the copy, and the session is told to commit them on their own, "core X to Y". An older plugin changes nothing and says to update the plugin in that agent. Each session is given the changelog between the two versions. An interactive Claude Code session reads the new copy with its first prompt; one started with its prompt (`claude -p`) read the old copy before the hook ran, and is told to ask for a `/clear` if its core is still the old one.
- **Local rules a newer core touched.** When the core is newer than the version the local workflow's `Core:` line names, the hook reads the changelog's lines between the two and lists the local rules that name a rule, setting or adapter those lines added, changed or retired, or that were proposed for the core in an issue the newer core took in. The session puts each to you as remove, keep or reword, and raises the `Core:` line on your yes; until then every start lists them again.
- **The note.** Each session is told which guards hold in it: one line when all of them do, the command guard included, and a line for each gap, such as a missing copy or guard file, git's hooks missing or another program's, a session started below the project's top folder, approvals off in Codex, or the command guard off on Windows. In a git worktree, which holds no git-ignored file, Claude Code's note counts the main checkout's `.claude/settings.local.json` off Windows, as Claude Code reads it there, and names the main checkout's `.reverse-ponytail/settings.local.json`, which Codex is handed; Codex's note names a missing `.codex/rules/reverse-ponytail.local.rules` where this machine's settings name other spellings, as Codex does not read the main checkout's.
- **Loading, in Codex.** Claude Code loads the files by `CLAUDE.md`. Codex reads a long file with one command and cuts its middle, so the hook hands a Codex session the core, the adapters, the local workflow and the settings whole.

- **Trust the hooks.** Codex runs a plugin's hooks only once they are trusted with `/hooks`, and again after an update changes one. Until then a session reads the files `AGENTS.md` names, and loses the core's middle.
- **Keep the shell's start quiet.** Codex runs a hook through the login shell, `$SHELL -lc` on Linux and macOS. A profile that prints text when the shell starts puts that text before the hook's answer, and Codex then takes the answer as plain text or drops it.
- **Windows.** Codex on Windows starts the hook through a PowerShell launcher, run by Windows PowerShell 5.1, which finds Python as `py -3`, `python` or `python3`. How Claude Code starts it on Windows is not yet checked.

## Before `/clear`

Type `/reverse-ponytail:learnings` in Claude Code, `$reverse-ponytail:learnings` in Codex, to have the session's learnings proposed, as the core's `rule.learnings` says: one line each, to the local workflow, `AGENTS.md`, the README's References or memory, written on your yes. A lesson of the loop any project would need is also proposed for the core, as an issue on this repository, filed on your yes. An agent never starts it on its own.

## The guards

The loop's gates are a commit, a push and a write to GitHub, each made only on the owner's yes; some commands it never runs, such as `git add -A`, `git stash`, a forced push or `--no-verify`. Setup writes guards for them that hold outside the agent:

| Guard | Holds |
| --- | --- |
| Claude Code's ask and deny rules | Under `ask`, a commit, a push and each gh command that writes to GitHub stop at Claude Code's own prompt, in auto mode and with every permission bypassed too; the forbidden commands are denied. Each rule is written for Bash and for PowerShell |
| Codex's prompt and forbidden lines | The same, for the words a command starts with; under `ask` a prompted command is refused where approvals are off |
| The command guard, a hook the plugin runs before each shell command | A forbidden command is refused wherever it sits: inside `bash -c`, `eval` or a here-document fed to a shell, behind a wrapper such as `env` or `sudo`, inside `$(...)`, after `git -C`, with its flag last, or through a git alias. Under `ask`, a commit, a push or a write to GitHub in a form the agent's own rules cannot see is refused, with the plain form to run; in Codex that is any command but plain words joined by `&&`, `\|\|`, `;`, a pipe or new lines. So is one in a spelling whose rules are not loaded in the session, with what puts them back: `git.exe` or `gh.exe` that no settings name, or one only `.reverse-ponytail/settings.local.json` names where the local rules file is missing, as in a Codex session in a git worktree. In a worktree it reads this machine's spellings from the main checkout. It reads the commands of Claude Code's Bash and Monitor tools and of Codex's shell tool, in a project with `.reverse-ponytail/settings.json`, and takes about 40 ms a command |
| git's `commit-msg` hook | No attribution line (`Co-Authored-By:`, `Claude-Session:`, "Generated with Claude" or "... Codex") in a commit's message |
| git's `pre-push` hook | No push that is not a fast-forward, and no pushed commit with an attribution line, however it was made |

What they do not hold:

- **Claude Code:** a session started in a subfolder on Windows, where neither settings file loads from the top folder; and its PowerShell tool, whose commands the command guard does not read.
- **Codex:** its rules see a plain script only: an option not right after the subcommand, `git -C` or `git -c` before it, a persistent flag before a gh subcommand (`gh issue --repo o/r comment`), and any command holding a redirect such as `2>&1`, a variable such as `$VAR`, `$(...)`, `FOO=bar` or a glob pass every line, and only the command guard refuses them. Where approvals go to Codex's reviewer agent, the reviewer answers the ask gate, and in a live check it approved commits and a push. A rules file that does not load stops Codex from starting.
- **The command guard:** it is off on Windows, in both agents, and where Python 3.8 or newer is not found; the session's start says so. It does not see a program built at run time (`$G stash`), text piped into a shell or handed to it as a here-string (`bash <<< ...`), a script file run or sourced, a second `-exec` of `find`, a command nested more than eight shells or substitutions deep, the shell's own functions and aliases, gh's own aliases (`gh alias set`), what `xargs` reads from its input, git run from another language, or input written into a running session. A fault of its own lets the command run, with one line saying it was not checked.
- **Both:** a commit a script or a program makes; git's hooks still refuse its attribution line or a forced push at the push, unless the push too is made with `--no-verify`.

Codex reads a project's rules files only once the project is trusted, and at its start. Claude Code takes a change to its settings at a session's next command.

## The owner's review

The loop has the owner review each prepared commit before it is made. The plugin names no review tool: the owner reviews the staged change their own way, and the agent waits for their word. A tool the owner names is read up from its own instructions and written into the project's local workflow. One such tool is agent-review.nvim, a Neovim plugin for Claude Code and Codex, which shows an agent's changes in Neovim and sends the comments back to it.
