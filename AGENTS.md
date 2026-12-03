# reverse-ponytail

A plugin for Claude Code and Codex that packages a human-governed development loop: plan, review, the owner's round, build, review, the owner's review, commit.

If your session-start text already holds the reverse-ponytail core (Codex's plugin hook hands this repository's `WORKFLOW.md`), skip the list below.

Otherwise, before any task, and again after a compaction, read these whole, in this order:

1. `WORKFLOW.md` - the core: the loop's rules, each step's backgrounds under it, and its settings and adapters.
2. `.reverse-ponytail/WORKFLOW.md` - this repository's local workflow: its own rules, and the values of the core's settings and adapters.
3. `.reverse-ponytail/settings.json`, and `.reverse-ponytail/settings.local.json` if it exists - the values a tool reads.
