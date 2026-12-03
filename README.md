# reverse-ponytail

A plugin for Claude Code and Codex that packages a human-governed development loop: plan, review, the owner's round, build, review, the owner's review, commit.

The loop's rules are the core, `WORKFLOW.md`, with its changelog `CHANGES.md`. A project keeps its own copy of the core, and its own rules and settings in a local workflow beside it; its agents load both at the start of each session.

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

- Python 3, for the settings check and the key check that setup runs. Without it, setup says the checks were skipped and goes on.
- jq, for the loading hook in Codex on Linux and macOS. Without it, the hook steps aside and Codex reads the files `AGENTS.md` names.

## Setting up a project

Start setup in the project: `/reverse-ponytail:setup` in Claude Code, `$reverse-ponytail:setup` in Codex. An agent never starts it on its own.

Setup asks which plan doc each agent writes plans in, and the command that runs the project's full test run with its time limit. It then shows each file it would write, and writes it on a yes:

| File | What it holds |
| --- | --- |
| `.reverse-ponytail/core/` | The copy of the core, `WORKFLOW.md` and `CHANGES.md`, and the adapters chosen: the procedures for the test run and the plan doc |
| `.reverse-ponytail/WORKFLOW.md` | The local workflow: the project's own rules, and the values of the core's settings, most of them still to be written |
| `.reverse-ponytail/settings.json` | The values a tool reads: the adapters chosen, the test run's command and time limit |
| `.gitignore` | `.reverse-ponytail/settings.local.json`, the file for this machine's own values |
| `CLAUDE.md` | Lines that import the core, the adapters, the local workflow and the settings, so Claude Code loads them whole |
| `AGENTS.md` | A block at its start naming the same files, for a Codex session whose hooks are not trusted yet |

Then it runs the settings check and the key check. The files are committed as one commit, like any change.

A project whose root `WORKFLOW.md` opens with the core's version line (`<!-- reverse-ponytail core ...`) is taken for the core's own repository, as this one is: setup makes no copy there, and the loading hook hands that root file.

## Loading in Codex

Claude Code loads the files by `CLAUDE.md`. Codex reads a long file with one command and cuts its middle, so the plugin has a loading hook that hands a Codex session the core, the adapters, the local workflow and the settings whole: at its start, after `/clear` and after each compaction.

- **Trust the hooks.** Codex runs a plugin's hooks only once they are trusted with `/hooks`, and again after an update changes one. Until then a session reads the files `AGENTS.md` names, and loses the core's middle.
- **Keep the shell's start quiet.** Codex runs a hook through the login shell, `$SHELL -lc` on Linux and macOS. A profile that prints text when the shell starts puts that text before the hook's answer, and Codex then takes the answer as plain text or drops it.
- **Windows.** The hook has a PowerShell side, run by Windows PowerShell 5.1. It has been tested by running the script itself; Codex on Windows has not run it yet.

## The owner's review

The loop has the owner review each prepared commit before it is made. The plugin names no review tool: the owner reviews the staged change their own way, and the agent waits for their word. A tool the owner names is read up from its own instructions and written into the project's local workflow. One such tool is agent-review.nvim, a Neovim plugin for Claude Code and Codex, which shows an agent's changes in Neovim and sends the comments back to it.
