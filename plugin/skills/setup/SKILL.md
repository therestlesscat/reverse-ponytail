---
name: setup
description: Set up reverse-ponytail's loop in this project - the copy of the core, the chosen adapters, the local workflow, the settings and the loading lines. Only when the user asks for it.
disable-model-invocation: true
---

# Set up reverse-ponytail in this project

The owner started this; never start it yourself. It writes files into the project, each shown and written only on the owner's yes (`rule.explicityes`), and changes nothing else. Committing them is the owner's, as for any change.

## 1. The plugin and the project

- The plugin's folder holds `core/`, `adapters/`, `templates/` and `bin/`. In Claude Code it is `${CLAUDE_PLUGIN_ROOT}`, which Claude Code fills in as a path. Where that is still a name in braces, not a path, as in Codex, the plugin's folder is two folders above the folder that holds this file; where that folder is not known, it is the one folder matching `${CODEX_HOME:-$HOME/.codex}/plugins/cache/reverse-ponytail/reverse-ponytail/*/`, written in PowerShell on Windows. Your shell sets no variable for it: write the path out. Below, `<plugin>` is that folder. In Claude Code, read the plugin's files with the Read tool, not the shell: a shell command that names the plugin's folder asks the owner's approval each time.
- The project is the top folder git finds where the session runs (`git rev-parse --show-toplevel`). With no git project there, say so and stop.
- The core's version is on the first line of `<plugin>/core/WORKFLOW.md`, `<!-- reverse-ponytail core <version> -->`; the plugin's is `version` in `<plugin>/.claude-plugin/plugin.json`. Open with both: "reverse-ponytail setup for this project (core <version>, plugin <version>)".
- A project whose root `WORKFLOW.md` opens with `<!-- reverse-ponytail core ` keeps the core itself, as reverse-ponytail's own repository does: its sessions load that root file. There, make no copy and no adapters, leave `CLAUDE.md` and `AGENTS.md` as they are, say why, and offer the rest of step 4.

## 2. What is there

List each file of step 4 the project already has, and each it lacks. Offer only what it lacks:

- `.reverse-ponytail/WORKFLOW.md` and the settings files are never rewritten once they exist; the lines setup adds to `.gitignore`, `CLAUDE.md` and `AGENTS.md` are added only where they are missing; a plan-doc import line goes in the reverse-ponytail block of `CLAUDE.md`, after the other adapter lines.
- A copy of the core whose version is not the plugin's core is left as it is; say so.
- An adapter the settings name that `.reverse-ponytail/core/adapters/` lacks is offered; one there that the settings no longer name is offered for removal, with the import line that names it.

## 3. Asked first

Ask these in one message, each with its choices, and wait for the answers. Where `.reverse-ponytail/settings.json` already exists, ask nothing: setup does not rewrite it, and the settings check in step 5 names anything it lacks.

a. The plan doc (`rule.plandoc`): in Claude Code, Claude Docs or a Markdown file in the work folder; in Codex, ChatGPT Pages or a Markdown file.
b. The full test run (`adapter.testrun`): the command that runs every suite, and its time limit in seconds.

Nothing else is asked. The local workflow's other settings stay "to be written" until a step needs one. The owner's review is their own, in whatever tool they like: no tool is asked about.

## 4. Each file, written on a yes

Show each file before it is written: a file setup writes, whole; a file it adds lines to, the lines and where they go; a file it copies, its source and size. Write each on the owner's yes, one by one, or all on one yes when the owner says so.

A copy is made by a command, never retyped. In Claude Code it is `reverse-ponytail-copy <file in the plugin> <destination>`, run by its name, as the plugin puts its `bin/` on the shell's path: Claude Code refuses a `cp` that names the plugin's folder, as an edit of a sensitive file. The file is named from the plugin's folder (`core/WORKFLOW.md`), the destination from the project's top folder, and a destination that ends in `/` gets the file's own name. In Codex it is the shell's own copy command, from `<plugin>`, never over a file that is there.

1. `.reverse-ponytail/core/WORKFLOW.md` and `.reverse-ponytail/core/CHANGES.md`: copied from `<plugin>/core/`.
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

   This project follows reverse-ponytail's loop: the core, the adapters it chose, its local workflow and its settings, loaded here in this order:

   @.reverse-ponytail/core/WORKFLOW.md
   @.reverse-ponytail/core/adapters/testrun-command.md
   @.reverse-ponytail/core/adapters/plandoc-<name>.md
   @.reverse-ponytail/WORKFLOW.md
   @.reverse-ponytail/settings.json
   @.reverse-ponytail/settings.local.json
   ```

7. `AGENTS.md`: this block added at its start, the file made if missing, so Codex's limit on the size of that file never cuts it. It is how a Codex session whose hooks are not trusted yet finds the same files.

   ```markdown
   ## reverse-ponytail

   If your session-start text already holds the reverse-ponytail core (Claude Code imports it, and Codex's plugin hook hands it), skip this block.

   Otherwise, before any task, and again after a compaction, read these whole, in this order:

   1. `.reverse-ponytail/core/WORKFLOW.md`: the core's rules and backgrounds.
   2. Each file in `.reverse-ponytail/core/adapters/`: the procedures this project chose.
   3. `.reverse-ponytail/WORKFLOW.md`: this project's local workflow.
   4. `.reverse-ponytail/settings.json`, and `.reverse-ponytail/settings.local.json` if it exists: the values the adapters use.
   ```

## 5. The checks

In the project, run the settings check, then the key check: in Claude Code `check-settings` and `check-keys` by their names, as for the copy; in Codex `python3 "<plugin>/bin/check-settings"` and `python3 "<plugin>/bin/check-keys"`, and on Windows, where `python3` is not found, `py -3` in its place. Give each result. In Claude Code on Windows, where they stop because `python3` is not found, run them as `py -3 "<plugin>/bin/check-settings"` and `py -3 "<plugin>/bin/check-keys"`, which asks the owner's approval. Where Python 3 is not found at all, say both checks were skipped for that, and go on.

## 6. The end

- Name the files written, to be committed as one commit on the owner's yes, staged by their paths (`rule.stagebypath`).
- In Claude Code: the loop loads from the next session, by `CLAUDE.md`.
- In Codex: the plugin's loading hook hands a session the whole core only once the plugin's hooks are trusted with `/hooks`, and again after an update changes them; until then a session reads the files `AGENTS.md` names, and a long file read with one command loses its middle.
