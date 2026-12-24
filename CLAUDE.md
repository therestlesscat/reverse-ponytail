# reverse-ponytail

A plugin for Claude Code and Codex that packages a human-governed development loop: plan, review, the owner's round, build, review, the owner's review, commit.

This repository follows its own core, `plugin/core/WORKFLOW.md`: its small base, `plugin/core/LOOP.md`, is loaded here and says when to read each step's rules in it. This repository's own rules, and the values of the core's settings and adapters, are in the local workflow, and the values a tool reads in the settings files. They are loaded here, in this order, from the working tree: never the installed plugin's copy of the core.

@plugin/core/LOOP.md
@.reverse-ponytail/WORKFLOW.md
@.reverse-ponytail/settings.json
@.reverse-ponytail/settings.local.json
@AGENTS.md
