# reverse-ponytail

A plugin for Claude Code and Codex that packages a human-governed development loop: plan, review, the owner's round, build, review, the owner's review, commit.

Before any task, and again after a compaction, read these two files whole, in this order:

1. `WORKFLOW.md` - the core: the loop's rules, each step's backgrounds under it, and its settings and adapters.
2. `.reverse-ponytail/WORKFLOW.md` - this repository's local workflow: its own rules, and the values of the core's settings and adapters.

In Codex, read `WORKFLOW.md` with one command, run with `max_output_tokens` of at least 40000: the file is about 28k tokens, and a smaller limit cuts out its middle.
