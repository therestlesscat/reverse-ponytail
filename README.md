# ![Assent — Delegate the coding, not the engineering.](docs/images/assent-banner.png)

Assent is a plugin for Claude Code and Codex that puts you in charge of planning and committing changes. You approve the plan before the agent writes code, and you review the staged changes before it commits. In the standard workflow, a fresh agent reviews both the plan and the implementation before you do.

[Install](#install) · [Set up a project](#set-up-a-project) · [Update](#update) · [Migrate from Reverse Ponytail](#migrate-from-reverse-ponytail) · [Troubleshooting](#troubleshooting)

![The standard Assent workflow. A fresh agent reviews the plan before you approve it and the tested change before you finish your review. A push requires a separate request.](docs/images/assent-workflow.png)

## How it works

1. **Decide what to build.** The agent drafts a plan for the issue. A fresh agent reviews it. You answer numbered questions in the document and decide when to start. For a change of a few lines, you can agree to take the short path and plan in chat.
2. **Review what changed.** When you give the go-ahead, the agent posts the plan on the issue and starts building. For each commit, it runs the tests and has a fresh agent review the change before handing it to you.
3. **Finish the review.** Inspect the staged changes in your preferred tool and give the agent your feedback. Once you finish the review, the agent commits. It pushes only when you ask.

**Short answers work.** Use `ar` to take a recommendation, or `y` when a question lists no options, a letter to choose a listed option, or `ar all` to accept every open recommendation. A sequence such as `ar ar` answers questions in order.

**Choose your review tool.** Assent waits for your word. If you name a tool, the agent reads its instructions and records the procedure in your project's local workflow. For example, [agent-review.nvim](https://github.com/therestlesscat/agent-review.nvim) shows changes in Neovim and sends your comments back to Claude Code or Codex.

### A decision in practice

Suppose a user requests the same download twice. You choose how the app should respond. The agent updates the plan and waits for you to authorize the build.

[![Illustrative terminal exchange. You choose B to reuse the active download. The agent then asks whether to post the plan and start building.](docs/images/assent-terminal.png)](docs/media/assent-walkthrough.mp4)

[View the 21-second walkthrough](docs/media/assent-walkthrough.mp4) · Silent, simulated exchange. The wording and layout are illustrative.

## Install

Use **Python 3.8 or newer**. On Windows, Claude Code also needs **Git for Windows** for Git Bash. Codex on Windows needs Git but can run without Git Bash. Both clients install only the `plugin/` directory.

Already using the old plugin? Follow the [migration guide](#migrate-from-reverse-ponytail) first.

### Claude Code

```sh
claude plugin marketplace add therestlesscat/assent
claude plugin install assent@assent
```

### Codex

```sh
codex plugin marketplace add therestlesscat/assent
codex plugin add assent@assent
```

> [!IMPORTANT]
> **Trust the loading hook after installation and every plugin update.** Codex trusts the plugin's files as a whole. Without trust, the hook cannot deliver the workflow, and `codex exec` gives no warning.

1. Start `codex` and type `/hooks`.
2. Open **SessionStart**, select **Loading assent's workflow**, and press `t` to trust it.
3. Check that the box shows `[x]`. Once trusted, Enter or Space toggles the hook on or off.
4. Start a new session for the change to take effect.

## Set up a project

Run setup inside the project. Only you can start it.

| Action | Claude Code | Codex |
| --- | --- | --- |
| Set up this project | `/assent:setup` | `$assent:setup` |
| Propose lessons before `/clear` | `/assent:learnings` | `$assent:learnings` |

Choose where each agent writes plans, the full test command and timeout, and any alternative spellings of `git` and `gh` on this machine. Setup shows you each proposed file change, waits for approval, then writes the files and runs the settings and key checks.

<details>
<summary><strong>Files setup creates or updates</strong></summary>

| Path | Purpose |
| --- | --- |
| `.assent/core/` | A project copy of `LOOP.md`, `WORKFLOW.md`, `WORKFLOW-BACKGROUND.md`, `CHANGES.md`, the license and the selected test and plan document adapters. |
| `.assent/WORKFLOW.md` | Project rules and values for core settings. Most of these values still need to be written. |
| `.assent/settings.json` | Tool-readable settings for the adapters, test command and timeout. |
| `.assent/settings.local.json` | Machine-specific spellings of Git and GitHub CLI commands, if any. |
| `.gitignore` | Keeps `.assent/settings.local.json` out of Git. |
| `CLAUDE.md` | Imports the loop, adapters, local workflow and settings in full for Claude Code. |
| `AGENTS.md` | Lists the same files at the top for Codex sessions without trusted hooks. |

Assent recognizes its own repository by the opening version line (`<!-- assent core ...`) in `plugin/core/WORKFLOW.md`. Setup skips the copy there and the hook supplies the adjacent `LOOP.md`.

</details>

## What the agent reads

Each project keeps a copy of the shared rules alongside its own workflow. The agent starts with a short guide and reads detailed instructions as it reaches each step.

![At session start the agent loads LOOP.md, the local workflow, adapters and settings. At each step it reads the relevant 2 to 23 KB of WORKFLOW.md.](docs/images/assent-context.png)

| Core file | What it explains |
| --- | --- |
| [LOOP.md](plugin/core/LOOP.md) | When each step starts and which rules always apply. |
| [WORKFLOW.md](plugin/core/WORKFLOW.md) | The detailed rules for each step. |
| [WORKFLOW-BACKGROUND.md](plugin/core/WORKFLOW-BACKGROUND.md) | The cases that led to those rules. |
| [CHANGES.md](plugin/core/CHANGES.md) | What changed between versions. |

**Context and cost.** The startup guide is about 8 KB. Each step reads 2–23 KB of the roughly 78 KB workflow. Reviewers also read the plan or change and surrounding code. Token use depends on the model and material. Before running two or more agents at once, the agent explains the cost and asks for approval.

### Session startup

The loading hook runs when either client starts a session, after `/clear`, and after each compaction. It reports anything that needs your attention. Codex displays the notice after your first prompt.

<details>
<summary><strong>How Assent updates the project copy and checks local rules</strong></summary>

- **Newer plugin core.** The hook replaces the project's core files, license and already selected adapters. It gives the session the intervening changelog and reports the uncommitted copy at each start until you commit it.
- **Older plugin.** The hook leaves the project copy alone and asks you to update that client's plugin.
- **Local rules.** If the local workflow's `Core:` version trails the core, the hook checks the intervening changelog for added, changed or retired rules, settings and adapters referenced locally. It also flags local proposals adopted through issues. You decide whether to remove, keep or reword each affected rule. The agent updates `Core:` with your approval. Until then, each start repeats the list.
- **Older Claude imports.** When an update first brings in `LOOP.md`, Assent tells the session once if `CLAUDE.md` still imports the entire core. Codex shows you the notice once. Claude Code repeats it until you replace that import with `LOOP.md` yourself or rerun setup. The previous behavior continues in the meantime.
- **Prompt timing.** Interactive Claude Code reads the updated copy on the first prompt. A session launched with `claude -p` has already read the old copy before the hook runs. If it still has the old core, it is instructed to ask for `/clear`.

</details>

<details>
<summary><strong>What the hook delivers and what you see</strong></summary>

Claude Code imports the files through `CLAUDE.md`. In Codex, a single command reading a long file can lose the middle. The hook supplies the complete startup guide, adapters, local workflow and settings. If the project has no `LOOP.md` yet, it supplies the full core instead.

The hook tells both clients about a missing core copy and tells Claude Code if its imported `LOOP.md` is missing. In a Git worktree, ignored files are absent, so the hook points to the main checkout's `.assent/settings.local.json` and supplies its full contents to Codex. Claude Code receives no note when there is nothing to report.

On screen, you'll see pending core changes, affected local rules, missing files, copy or hook failures, and an older installed plugin. For example:

```text
assent: the core's copy went from 0.22.0.121 to 0.23.0.122 and is not committed yet.
  What changed: .assent/core/CHANGES.md
```

The hook stays quiet when no action is needed. It ignores unrelated uncommitted files and newer published versions you have yet to install.

</details>

## Before clearing a session

Run `/assent:learnings` in Claude Code or `$assent:learnings` in Codex before `/clear`. You initiate this step. Under `rule.learnings`, the agent proposes each lesson in one line and suggests a destination in the local workflow, `AGENTS.md` or memory. You approve what gets written.

![You ask for lessons, the agent proposes them, and you approve which ones to keep in the local workflow, AGENTS.md or memory for future sessions.](docs/images/assent-learnings.png)

You can separately ask at any time to propose a shared core rule. The agent checks `rule.corefit`, searches this repository's existing issues, and shows you the full issue text. It files the proposal only with your approval.

## Update

### Claude Code updates

For this marketplace, automatic updates are off by default. To enable them, open `/plugin` → **Marketplaces** → **assent** → **Turn on auto-update**. This option appears only under Marketplaces. Claude Code then fetches updates in the background within about ten minutes of the first message in a session.

To update manually, run these commands in the project.

```sh
claude plugin marketplace update assent
claude plugin update assent@assent
```

Run `/reload-plugins` or restart Claude Code. An open session keeps its loaded plugin version even after `/clear`.

<details>
<summary><strong>Switch a Claude Code installation from rc to main</strong></summary>

A marketplace added with `#rc` stays on that branch. Removing the marketplace also uninstalls Assent from **every project**. To switch, run:

```sh
claude plugin marketplace remove assent
claude plugin marketplace add therestlesscat/assent
claude plugin install assent@assent
```

For a project or local installation, run the install command inside each relevant project with its original `--scope project` or `--scope local` option.

</details>

### Codex updates

Codex fetches updates at startup. To fetch one immediately:

```sh
codex plugin marketplace upgrade assent
```

Start a new session, [trust the hook again](#codex), then start another session to use it.

## Migrate from Reverse Ponytail

The plugin used the name `reverse-ponytail` until version `0.27.2`. The old installation cannot update to Assent automatically.

> [!WARNING]
> Everyone working on the project should replace the plugin **before pulling the commit that moves the project**. The old plugin cannot find a migrated project.

### 1. Replace the plugin

<details>
<summary><strong>Claude Code migration</strong></summary>

First uninstall the old plugin in each project where you installed it with a project or local scope. Use the original scope, replacing `project` with `local` where applicable. Continue if Claude Code says the plugin is missing, which can happen after an update.

```sh
claude plugin uninstall reverse-ponytail@reverse-ponytail --scope project
```

Replace the marketplace once.

```sh
claude plugin marketplace remove reverse-ponytail
claude plugin marketplace add therestlesscat/assent
```

Install once for all projects, or repeat inside each scoped project with the original scope option.

```sh
claude plugin install assent@assent
```

Remove any leftover entry ending in `@reverse-ponytail` from `.claude/settings.json` or `.claude/settings.local.json`.

</details>

<details>
<summary><strong>Codex migration</strong></summary>

```sh
codex plugin remove reverse-ponytail@reverse-ponytail
codex plugin marketplace remove reverse-ponytail
codex plugin marketplace add therestlesscat/assent
codex plugin add assent@assent
```

[Trust the loading hook](#codex) using `/hooks`.

</details>

### 2. Move each project

Run [setup](#set-up-a-project) in each existing project. It previews the folder move from `.reverse-ponytail/` to `.assent/`, the ignore rules, and updated references in `CLAUDE.md`, `AGENTS.md` and the local workflow. Approve the changes to proceed. Until then, Assent reports the old folder at every session start and stays inactive in that project.

### 3. Move local settings in other clones

Move your own `.reverse-ponytail/settings.local.json` to `.assent/`. Startup reminders continue until you do. **Keep this file out of commits on older branches.** Their ignore rules may leave the moved file visible as a new file.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Codex misses workflow instructions | Check `/hooks` after each update. Without a trusted, enabled hook, Codex falls back to the files listed in `AGENTS.md` and may truncate long files. |
| Codex ignores the hook response | On Linux and macOS, Codex uses `$SHELL -lc`. Output from your login profile can make Codex treat the response as plain text or discard it. Keep shell startup quiet. |
| Claude Code on Windows reports a startup failure | Install Git for Windows. Claude Code runs the hook in Git Bash. Its PowerShell fallback cannot launch this hook, so startup actions and setup's copy and check commands fail. The core still loads through `CLAUDE.md`. |
| Startup says hooks are off | Check for Python 3.8+. Without it, core replacement, Codex workflow delivery and setup checks are skipped. Codex falls back to `AGENTS.md`. Both agents receive and display a one-line notice, Codex after the first prompt. |

<details>
<summary><strong>How the launcher finds Python</strong></summary>

Every hook and every command except `assent-copy` uses Python. The launcher looks for `python3`, `python` or `py`. It skips the Microsoft Store alias on Windows and the macOS `/usr/bin/python3` placeholder before Apple's Command Line Tools are installed.

On Windows, Codex runs the launcher in Windows PowerShell 5.1 and looks for `py -3`, `python` or `python3`. The launcher tells Python Install Manager to avoid installing Python. Only the manager's own configuration file or an administrator's policy can override that request.

</details>

## Development and license

Use [main](https://github.com/therestlesscat/assent/tree/main) for ready-to-use changes. Work in progress lands on [rc](https://github.com/therestlesscat/assent/tree/rc) first. Until v1, the development version combines three numbers updated with plugin changes and the repository commit count, for example `0.23.0.124`.

Assent uses the [MIT license](LICENSE). Setup places a copy in `.assent/core/LICENSE`. Existing projects receive it with the next newer core or when setup runs again. It covers the files in that directory only. Your project's own files keep their existing licensing.
