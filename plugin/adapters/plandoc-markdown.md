# Adapter: the plan doc as a Markdown file

Where neither Claude Docs nor ChatGPT Pages is used, a plan is a Markdown file in the project's work folder (`rule.plandoc`, `setting.workfolder`), which git ignores: `plans/issue<N>/plan.md` there. Until the local workflow names the work folder, ask the owner where it is before the first plan.

- Chat gets a short line, and the file's path once the round's review is dealt with, whatever a tool asks (`rule.planreview`). A new plan for an issue that already has one is `plan-2.md` beside it, and so on, named in the old plan's byline (`rule.newroottab`).
- The owner reads the file and answers in it: under a question, or on a line of its own that starts with `> owner:`. Each is answered on the line after it, starting with `> agent:`, as a comment is answered in its own thread.
- The byline holds the date; a line under it names each round and what prompted it (`rule.editinplace`).
- Each round is one write, after the owner's last read. Before it, the file as the owner left it is copied beside it as `plan-r<round>.md`, so every round is kept; then only the parts that change are changed, and every answer the owner typed is carried over.
- When the owner says they responded, in any words, read the whole file and compare it with the last round's copy before anything else (`rule.readall`).
- The Final is `final.md` beside it (`rule.finaltab`), cleaned as `rule.cleanfinal` says. An agent's report is a file beside it (`rule.savereport`). In Claude Code the report is the input of the agent's last `SubagentHandback` call in its transcript; a script copies it into the file, so it is never retyped or shortened, and the transcript is never read into context.
