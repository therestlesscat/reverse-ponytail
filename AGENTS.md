# reverse-ponytail

A plugin for Claude Code and Codex that packages a human-governed development loop: plan, review, the owner's round, build, review, the owner's review, commit.

Before any task, and again after a compaction, read these two files whole, in this order:

1. `work/interim/WORKFLOW.md` - the interim loop, agent-review.nvim's WORKFLOW.md at `31d0e70`, which this repository follows until #3's last commit.
2. `.reverse-ponytail/WORKFLOW.md` - this repository's local workflow: its own rules and settings.

`work/interim/WORKFLOW.md` is git-ignored. When it is missing, make it from a clone of agent-review.nvim:

```sh
mkdir -p work/interim
git -C <agent-review.nvim clone> show 31d0e70:WORKFLOW.md > work/interim/WORKFLOW.md
```
