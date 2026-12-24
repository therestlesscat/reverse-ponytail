---
name: setup
description: Set up reverse-ponytail's loop in this project - the copy of the core, the chosen adapters, the local workflow, the settings and the loading lines. Only when the user asks for it.
disable-model-invocation: true
---

# Set up reverse-ponytail in this project

The owner started this; never start it yourself. It writes files into the project, each shown and written only on the owner's yes (`rule.explicityes`), and changes nothing else. Committing them is the owner's, as for any change.

## 1. The plugin and the project

- The plugin's folder holds `core/`, `adapters/`, `templates/`, `bin/` and `LICENSE`. In Claude Code it is `${CLAUDE_PLUGIN_ROOT}`, which Claude Code fills in as a path. Where that is still a name in braces, not a path, as in Codex, the plugin's folder is two folders above the folder that holds this file; where that folder is not known, it is the one folder matching `${CODEX_HOME:-$HOME/.codex}/plugins/cache/reverse-ponytail/reverse-ponytail/*/`, written in PowerShell on Windows. Your shell sets no variable for it: write the path out. Below, `<plugin>` is that folder. In Claude Code, read the plugin's files with the Read tool, not the shell: a shell command that names the plugin's folder asks the owner's approval each time.
- The project is the top folder git finds where the session runs (`git rev-parse --show-toplevel`). With no git project there, say so and stop.
- The core's version is on the first line of `<plugin>/core/WORKFLOW.md`, `<!-- reverse-ponytail core <version> -->`; the plugin's is `version` in `<plugin>/.claude-plugin/plugin.json`. Open with both: `reverse-ponytail setup for this project (core <version>, plugin <version>)`.
- A project whose `plugin/core/WORKFLOW.md` opens with `<!-- reverse-ponytail core ` keeps the core itself, as reverse-ponytail's own repository does: its sessions load the `LOOP.md` beside that file. There, make no copy and no adapters, leave `CLAUDE.md` and `AGENTS.md` as they are, say why, and offer the rest of step 4.

## 2. What is there

List each file of step 4 the project already has, and each it lacks. Offer only what it lacks:

- `.reverse-ponytail/WORKFLOW.md` is never rewritten once it exists, and a value already in a settings file is never changed: setup only adds a key a settings file lacks, on a yes; the lines setup adds to `.gitignore`, `CLAUDE.md` and `AGENTS.md` are added only where they are missing; a plan-doc import line goes in the reverse-ponytail block of `CLAUDE.md`, after the other adapter lines.
- A `CLAUDE.md` that imports `.reverse-ponytail/core/WORKFLOW.md`, as setup wrote it before the core had `LOOP.md`, loads the whole core: where the copy holds a `LOOP.md` whose first line names the copy's version, offer to change that one line to `@.reverse-ponytail/core/LOOP.md`, with what stands before `.reverse-ponytail` in it kept, such as the `../` of one in `.claude/CLAUDE.md`. Where the copy holds that file and the block in `AGENTS.md` still lists `.reverse-ponytail/core/WORKFLOW.md` first, offer the block step 4 gives, whatever `CLAUDE.md` imports. A line or a block the owner keeps still works; the hook names a kept `CLAUDE.md` line on screen at every start of Claude Code.
- A copy of the core whose version is not the plugin's core is left as it is; say so.
- An adapter the settings name that `.reverse-ponytail/core/adapters/` lacks is offered; one there that the settings no longer name is offered for removal, with the import line that names it.

## 3. Asked first

Ask these in one message, each with its choices, and wait for the answers. Where `.reverse-ponytail/settings.json` already exists, ask only c, and only where neither settings file has `commands`: a value already there is never asked again or changed.

a. The plan doc (`rule.plandoc`): in Claude Code, Claude Docs or a Markdown file in the work folder; in Codex, ChatGPT Pages or a Markdown file.
b. The full test run (`adapter.testrun`): the command that runs every suite, and its time limit in seconds.
c. The git and gh this machine has. List what `command -v git git.exe gh gh.exe` finds in bash, or `Get-Command git, gh -All` in PowerShell, numbered, each with its path. Plain `git` and `gh` need no entry; ask which others the sessions run, by number, or a path to use in place of one, or none.

Nothing else is asked. The local workflow's other settings stay "to be written" until a step needs one. The owner's review is their own, in whatever tool they like: no tool is asked about.

## 4. Each file, written on a yes

Show each file before it is written: a file setup writes, whole; a file it adds lines to, the lines and where they go; a file it copies, its source and size. Write each on the owner's yes, one by one, or all on one yes when the owner says so.

A copy is made by a command, never retyped. In Claude Code it is `reverse-ponytail-copy <file in the plugin> <destination>`, run by its name, as the plugin puts its `bin/` on the shell's path: Claude Code refuses a `cp` that names the plugin's folder, as an edit of a sensitive file. The file is named from the plugin's folder (`core/WORKFLOW.md`), the destination from the project's top folder, and a destination that ends in `/` gets the file's own name. In Codex it is the shell's own copy command, from `<plugin>`, never over a file that is there.

1. `.reverse-ponytail/core/WORKFLOW.md`, `.reverse-ponytail/core/LOOP.md`, `.reverse-ponytail/core/WORKFLOW-BACKGROUND.md` and `.reverse-ponytail/core/CHANGES.md`: copied from `<plugin>/core/`; and `.reverse-ponytail/core/LICENSE`, the license the files in that folder are under, copied from `<plugin>/LICENSE`.
2. `.reverse-ponytail/core/adapters/`: copied from `<plugin>/adapters/`: `testrun-command.md`, and `plandoc-<name>.md` for each agent's plan doc, `<name>` being `claude-docs`, `chatgpt-pages` or `markdown`.
3. `.reverse-ponytail/WORKFLOW.md`, the project's local workflow: copied from `<plugin>/templates/WORKFLOW.md`.
4. `.reverse-ponytail/settings.json`, from the answers:

   ```json
   {
     "adapters": {
       "testrun": { "name": "command", "command": "<the command>", "timeout": <seconds> },
       "plandoc": { "claude": { "name": "<claude-docs or markdown>" }, "codex": { "name": "<chatgpt-pages or markdown>" } }
     }
   }
   ```

5. `.gitignore`: the line `.reverse-ponytail/settings.local.json`, added at its end on a line of its own, the file made if missing. That file holds this machine's own values.
6. `CLAUDE.md`: these lines added at its end, starting on a line of their own, the file made if missing, `<name>` being Claude Code's plan doc. Claude Code loads each whole at a session's start, and skips a file that does not exist.

   ```markdown
   ## reverse-ponytail

   This project follows reverse-ponytail's loop: the core's `LOOP.md`, which says when to read the rules of each step, the adapters it chose, its local workflow and its settings, loaded here in this order:

   @.reverse-ponytail/core/LOOP.md
   @.reverse-ponytail/core/adapters/testrun-command.md
   @.reverse-ponytail/core/adapters/plandoc-<name>.md
   @.reverse-ponytail/WORKFLOW.md
   @.reverse-ponytail/settings.json
   @.reverse-ponytail/settings.local.json
   ```

7. `AGENTS.md`: this block added at its start, the file made if missing, so Codex's limit on the size of that file never cuts it. It is how a Codex session whose hooks are not trusted yet finds the same files.

   ```markdown
   ## reverse-ponytail

   If your session-start text already holds the reverse-ponytail core's `LOOP.md` (Claude Code imports it, and Codex's plugin hook hands it), skip this block.

   Otherwise, before any task, and again after a compaction, read these whole, in this order:

   1. `.reverse-ponytail/core/LOOP.md`: the loop's steps, which says when each step's rules, in `.reverse-ponytail/core/WORKFLOW.md`, are read. The cases each rule was learned from are in `.reverse-ponytail/core/WORKFLOW-BACKGROUND.md`: read a rule's background there when its edge is unclear, not at the start.
   2. Each file in `.reverse-ponytail/core/adapters/`: the procedures this project chose.
   3. `.reverse-ponytail/WORKFLOW.md`: this project's local workflow.
   4. `.reverse-ponytail/settings.json`, and `.reverse-ponytail/settings.local.json` if it exists: the values the adapters use.
   ```

8. `.reverse-ponytail/settings.local.json`: the spellings named in c, as `{"commands": {"git": [...], "gh": [...]}}`, each as the sessions run it; where the file exists without `commands`, that key is added. A spelling not named is not written.

## 5. The checks

In the project, run the settings check and the key check: in Claude Code `check-settings` and `check-keys` by their names, as for the copy; in Codex `sh "<plugin>/bin/check-settings"` and `sh "<plugin>/bin/check-keys"`, and on Windows `powershell -NoProfile -ExecutionPolicy Bypass -File "<plugin>/hooks/run.ps1"` followed by `check-settings` or `check-keys`. Give each result. Where they say Python 3.8 or newer was not found (exit 3), say the two checks were skipped for that, once, with what to install, and go on.

## 6. The end

- Name the files written.
- In Claude Code: the loop loads from the next session, by `CLAUDE.md`. From then on, at each session's start, the plugin's hook gives it a note of what it should know about the project's files, and replaces the copy of the core when an updated plugin carries a newer one. What the owner has to act on is shown on screen too: a copy that is not committed yet, at every start until it is.
- In Codex: the plugin's loading hook hands a session the core's `LOOP.md` and the files step 4's `AGENTS.md` block lists after it, with the same note, the same replacement of the copy and the same lines on screen, only once the plugin's hooks are trusted with `/hooks`, and again after each update of the plugin; until then a session reads the files `AGENTS.md` names, and a long file read with one command loses its middle.
- Before `/clear`, the owner types `/reverse-ponytail:learnings` in Claude Code, `$reverse-ponytail:learnings` in Codex, to have the session's learnings proposed (`rule.learnings`).
