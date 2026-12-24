# reverse-ponytail

A plugin for Claude Code and Codex that packages a human-governed development loop: plan, review, the owner's round, build, review, the owner's review, commit.

If your session already holds the reverse-ponytail core (Claude Code imports it from `CLAUDE.md`; Codex's plugin hook hands this repository's `plugin/core/LOOP.md`), skip the list below.

Otherwise, before any task, and again after a compaction, read these whole, in this order:

1. `plugin/core/LOOP.md` - the loop's steps, and when to read each step's rules, which are in `plugin/core/WORKFLOW.md`, with the core's settings and adapters. The cases each rule was learned from are in `plugin/core/WORKFLOW-BACKGROUND.md`, which no session loads: read a rule's background there when its edge is unclear.
2. `.reverse-ponytail/WORKFLOW.md` - this repository's local workflow: its own rules, and the values of the core's settings and adapters.
3. `.reverse-ponytail/settings.json`, and `.reverse-ponytail/settings.local.json` if it exists - the values a tool reads.

## What this project is

reverse-ponytail is a plugin for Claude Code and Codex that carries one thing: a loop for how an agent works with a project's owner - plan, review, the owner's round, build, review, the owner's review, commit.

- The core, `plugin/core/WORKFLOW.md`, is that loop, written to fit any project. It says how an agent goes through the loop's steps and works with the owner, never how a project runs itself.
- What is a project's own - its versioning, branches, test command, labels, commit size - is the project's to decide, in its local workflow. The core names some of it as settings, and enforces nothing about any of it.
- The plugin's own machinery is narrow: it loads the core's small base, `LOOP.md`, into each session, which says when to read each step's rules, keeps a project's copy of the core current, and runs the learnings step.
- This repository runs the loop on itself. How it versions its own plugin is this repository's own, like any project's, and never goes into the core.

Before proposing a change to the core, check it against [rule.corefit](plugin/core/WORKFLOW.md#rule.corefit), the same check an agent in any other project runs before it proposes one. A rule that only this repository needs goes in its local workflow.
