<!-- reverse-ponytail core 0.1.0 -->

# The loop: from an issue to a commit

Every change goes through these steps, in this order. Each step's rules come first, each a short line named by a key; under them, "Where these come from" keeps what each rule was learned from: the bullets that stood in model-manager's `AGENTS.md`, then entries written from an agent's notes and another project's file, the cases agent-review.nvim learned its own rules from, and what the owner established, each written as a statement. Read the rules; read a background when a rule's edge is unclear.

**The plan doc** is a Claude Doc when the work is in Claude Code, and a ChatGPT Page when it is in Codex ([rule.plandoc](#rule.plandoc)). Every rule or background below that names the plan doc or a Claude Doc means either. Where one names a tab, a revision or an export, that is how a Claude Doc does it; a ChatGPT Page does the same by its own means.

The rest - the code, its data and its tests, versions, branches, the facts learned the hard way - is in the project's own files: its `AGENTS.md` or `CLAUDE.md`, and its local workflow, `.reverse-ponytail/WORKFLOW.md`. A change to the loop is made in that local workflow, or in this file in reverse-ponytail itself, never in memory ([rule.loopchange](#rule.loopchange)).

This loop was combined from two projects' workflows: sd-webui-forge-model-manager's, where most of its rules were learned, and agent-review.nvim's, which took that loop whole on 2026-11-26 and added what only it needed. When agent-review.nvim took that loop, where its earlier rules and model-manager's disagreed, model-manager's were kept.

*The backgrounds.* Under each step's "Where these come from", the bullets before the first note naming another origin are as they stood in sd-webui-forge-model-manager's root `AGENTS.md` until 2026-11-26. "This file" in one is that file. A section named in quotes with no file is one of its sections; "How to work here", "Asking, and changing", "Commits, pushes and issues", "Getting it right", "Conventions" and "Proving a change" are where these bullets stood there. An issue number with no repository's name, in a background from model-manager, is sd-webui-forge-model-manager's.

## The loop

1. **Take the issue** - search first; read the open issues on the same path.
2. **Write the plan** - in a plan doc: where, before and after, the
   alternatives, the checks, the commits; the questions last.
3. **Plan review** - a fresh agent reads each round before it goes to the
   owner.
4. **The owner's round** - read the doc and every thread; one write a round;
   back to 3 until the questions are answered.
   *Gate:* the owner's yes to post it and to start building, asked in one
   message once the answers are applied and the Final tab written.
5. **Post, then build** - the Final on its issue first; then one commit at a
   time.
6. **Prepare the commit** - the full test run ([adapter.testrun](#adapter.testrun)), the version, the message, staged by path.
7. **Build review** - a fresh agent for each commit reads it against the plan
   as posted.
8. **The owner's review** - the owner reviews the prepared commit in the
   review tool ([adapter.review](#adapter.review)); every comment answered.
   *Gate:* the owner's yes. Commit, tag when it carries a version, and back to
   5 for the next commit.
9. **After the last commit** - push only when asked; before `/clear`, the
   session's learnings are proposed.

## 1. Take the issue

- <a id="rule.issuefirst"></a>**rule.issuefirst:** Every change has an issue before its plan is posted; work a check turned up gets one too. Repo maintenance - the agents' own files, such as a move of the local workflow - needs none (background: step 5).
- <a id="rule.searchfirst"></a>**rule.searchfirst:** Before drafting an issue, search every issue's title and body, and the history's "Fixes #N", unpushed commits included. A finding goes on the issue that already holds it.
- <a id="rule.related"></a>**rule.related:** Before a plan's first draft, read the open issues on the same path, its "Related issues" first. An issue whose gain another open issue takes is planned with it, each part's gain weighed with the agreed follow-ups done; the smallest change is tried on a prototype before a larger one is designed.
- <a id="rule.oneatatime"></a>**rule.oneatatime:** Issues grouped together still come one at a time: each planned, built and committed on its own. Two in one plan only when that is clearly faster, saying why.
- <a id="rule.midtask"></a>**rule.midtask:** An issue asked for in the middle of a task is filed at once, with no plan. Only the half that is new; the issue holding the rest is named; a word with two meanings goes under "To decide" and is asked. No text is shown for approval first; the reply gives the link and the reading taken.
- <a id="rule.labels"></a>**rule.labels:** A new issue gets a type and an area, from the labels [setting.labels](#setting.labels) names. The label for the next release's work (about ten issues, bug fixes mixed with changes a user sees) or the one for the shortlist for the weeks after goes on only when the owner places it; an issue with neither waits for later. Issues planned together are sub-issues of one parent issue. A label is created on GitHub when it is first needed.
- <a id="rule.issuetext"></a>**rule.issuetext:** An issue lets someone take it up without redoing the work: what the user sees; why, with the code by file, function and line; every case seen, by the shape of its data; how to see it, with a made-up example; what a fix touches; what is not yet known. Its text follows [rule.publictext](#rule.publictext). Before a draft is shown, each section is checked to be there, and what was seen is told apart from what was counted or read from code.
- <a id="rule.noreproduce"></a>**rule.noreproduce:** An issue that does not reproduce, or works again with no commit shown to fix it, is not closed: it gets a comment - what was tested, on which version, what would settle it - and the two labels [setting.labels](#setting.labels) names for it.
- <a id="rule.onereading"></a>**rule.onereading:** An ask that can be read more than one way is taken in one reading, and the reply says which.

### Where these come from

*Backs [rule.related](#rule.related).*

- **An issue whose gain another open issue takes is planned with it.** Before a plan's first draft, the open issues on the same path are read, the issue's own "Related issues" first. Each part's gain is weighed with the agreed follow-ups done, and the smallest change is tried on a prototype before a larger one is designed. #433's plan agreed #407 next in question 1, and went 13 rounds, six reviews and 1,134,565 tokens on hash columns, an object for the image's side and a kept list that #407 mostly made unnecessary. A side agent said so, and the owner judged those rounds wasted time and said #433 and #407 should have been planned as one. One lookup wrapped around unchanged code took a press of 365 checkpoints from 7.6 s to 0.2 s (2026-11-24).

*Backs [rule.searchfirst](#rule.searchfirst).*

- **A finding goes on the issue that already holds it.** Before an issue is drafted, every issue's title and body is searched, and the history's "Fixes #N", unpushed commits included. Of the 2026-10-21 stress test's eight drafts, three belonged to existing issues (#297, #207, and a case #309 listed itself), and #309 had an unpushed "Fixes #309": a comment there would land on an issue about to close. The owner had to ask both times.

*Backs [rule.labels](#rule.labels), [rule.noreproduce](#rule.noreproduce).*

- **The backlog is GitHub's open issues, each with a type (`bug`, `enhancement` or `code-refactor`) and an area.** `next` marks the work planned for the next release, about ten issues mixing bug fixes with changes a user sees; `backlog` the shortlist for the weeks after; an open issue with neither waits for later. Issues planned together are sub-issues of one parent issue. A new issue gets a type and an area, and `next` or `backlog` only when the owner places it: until 2026-11-26 `backlog` went on every issue the owner opened, 92 of 114 open issues carried it, and it said nothing. An issue that does not reproduce, or works again with no commit shown to fix it, is not closed: it gets a comment - what was tested, on which version, what would settle it - and the labels `investigate` and `low-priority`.

*From the agent's notes, brought here on 2026-11-26:*

- **[rule.oneatatime](#rule.oneatatime): issues grouped together still come one at a time.** On 2026-10-08 one plan covered #195 and #196, grouped as "handled together". The owner said a group only means the issues come one after another: each is planned, built and committed on its own. Two go in one plan only when doing them together is clearly faster, and the plan says why.

- **[rule.midtask](#rule.midtask): an issue asked for mid-task is filed at once.** During #434 (2026-11-24) the owner asked for issues mid-task twice, the second time for issues and no other work, and took each of #437 to #440 as filed, with no plan and no text shown first. The open issues are searched first and only the half that is new is filed, naming the one that holds the rest (#440's Hidden state beside #361's rating). A word with two meanings goes under "To decide" and is asked in the reply (#439's term for a checkpoint's kind, read as its base model). The reply gives the link and the reading taken; then the work goes on.

- **[rule.issuetext](#rule.issuetext): an issue lets someone take it up without redoing the work.** The first drafts of #306 to #313 listed findings and ids only, and on 2026-10-19 the owner sent them back: a short issue draft still keeps every finding's information. Gathering the missing parts changed three findings: Forge's DPM++ 2M fallback, the existing missing-file notice, and a 948-image case behind one odd image. An issue carries what the user sees; why, with the code by file, function and line, ours and Forge's; every case seen, by the shape of its data and the values on each side; how many cases one library has, counted read-only; how to see it, with a made-up example; what a fix touches; what is not yet known or was not tried. No image, model or version from the owner's library by id, name or file ([rule.publictext](#rule.publictext)): an earlier note said "image ids as plain numbers", #309 and #331 carry ids, and the owner questioned the image ids in a 2026-11-02 draft. Before a draft is shown, each section is checked to be there, what was seen is told apart from what was counted or read from code, and the draft is searched for ids.

*From the owner, on the plan of model-manager's WORKFLOW.md, 2026-11-26:*

- **[rule.issuefirst](#rule.issuefirst): repo maintenance needs no issue.** Asked to file an issue for moving model-manager's loop out of its AGENTS.md, the owner ruled it repo maintenance, which needs no issue (2026-11-26).

## 2. Write the plan

- <a id="rule.askfirst"></a>**rule.askfirst:** No code change unless asked. Suggest improvements only when invited. Ask before changing anything, and say what you are about to change.
- <a id="rule.approvedplan"></a>**rule.approvedplan:** No change without an approved plan. An ask to start on a piece of work, such as an issue, asks for a plan, not code; an issue's own "What" is not one.
- <a id="rule.plancontents"></a>**rule.plancontents:** A plan says where each thing lives and how it is stored; what each change does, function by function, before and after; the alternatives, pros and cons side by side; what is old and what this work makes new; what it costs (a migration, each platform [setting.platforms](#setting.platforms) names, data already stored); how it is tested, each check failing on the old code first; the commits in build order; the version of each, once versioning exists.
- <a id="rule.settingchange"></a>**rule.settingchange:** A plan that adds a setting says what changing it does to work under way: something running, paused or queued, a review already open, a reply being waited on.
- <a id="rule.plandoc"></a>**rule.plandoc:** A plan is a doc the owner can comment on - a Claude Doc when the work is in Claude Code, a ChatGPT Page when it is in Codex - and the doc is the plan. Chat gets a short line and the link; a comment is answered in its own thread.
- <a id="rule.plainwords"></a>**rule.plainwords:** What before where: a part's job in plain words, its code name after or in a closing "Code:" line. A "Words this plan uses" table when more than a few codebase terms; actions named as the user meets them, not by the function they call; a mechanism told as a short story - what happens, the moment it goes wrong, how likely; tests as situations - today, after, new or a guard - with "fails first" and "guard" said once; each part opens with an italic "In short:" line or two, the part in plain words, written in the same write as the part and left out of the Final tab; file:line only where it helps look something up.
- <a id="rule.headings"></a>**rule.headings:** The usual headings - Words this plan uses, What and why, the change, what it costs, tests, version and not in this issue, Questions - each kept short. Cut repetition, never data.
- <a id="rule.diagram"></a>**rule.diagram:** A change to how something decides (a flow, a branch, a fallback, a race) gets a diagram of the old logic and the new, drawn in the first draft, never asked about. The Final tab carries it as mermaid.
- <a id="rule.mockup"></a>**rule.mockup:** A plan that adds UI - a window, a page, a control, a keymap or a command - says what it shows, what each line or row holds, what each control or key does, and what is shown while work is running and after it ends; with a mock-up.
- <a id="rule.forandagainst"></a>**rule.forandagainst:** Every suggestion - an option recommended, an idea for scope, a question's recommendation - gets a for and against table of its own, and how complex the change is, lines of code one measure, not the measure: files and shared modules touched, new state or storage (a setting, a file format), new moving parts (a watcher, a job, a server), what else runs through the code, the tests, each platform [setting.platforms](#setting.platforms) names. A proposal names what a new thing contains and why it exists, before its costs.
- <a id="rule.questions"></a>**rule.questions:** Questions are design decisions, numbered, each with a recommendation, each standing on its own: its terms and why they matter explained first, with a concrete case of what goes wrong. What only presents the plan - a diagram, a table, a mock-up - and costs minutes is put in the draft, not asked, and the round's line says so.
- <a id="rule.removal"></a>**rule.removal:** Dropping something the owner asked for is asked as a removal: named, said to be the owner's ask, keep or drop. Size is shown as cost, never as the reason. A yes to the larger choice is not that answer.
- <a id="rule.scope"></a>**rule.scope:** Scope is the owner's: asked about a shared part, show the code shape before changing anything. A behaviour change found inside a refactor becomes its own issue unless the owner folds it in.
- <a id="rule.ownfinding"></a>**rule.ownfinding:** A plan stays on its own finding. Anything beyond it, from a reviewer or a side agent, goes to the owner as a question of its own, with its cost, before it enters the plan.
- <a id="rule.unchanged"></a>**rule.unchanged:** "Unchanged" in a plan means byte for byte: code the plan calls unchanged is not moved into shared helpers while building.
- <a id="rule.sharedhelper"></a>**rule.sharedhelper:** A plan that moves an existing function's steps into a shared helper names the checks covering each moved path, and adds a guard, run on the old code, for a path none covers. Each moved step is broken against the suites as they stood before the change, not the change's own.
- <a id="rule.removesearch"></a>**rule.removesearch:** A plan that removes a route, a function, a command or a setting searches the project's `AGENTS.md` files, its workflow files - its local workflow, and the core where the project writes it - and the memory notes for it.
- <a id="rule.commitsize"></a>**rule.commitsize:** The plan lists its commits, each within the size [setting.commitsize](#setting.commitsize) names, tests included, in build order: part, files, checks, size, version, what it needs built first. Each is a part that works on its own. Over the largest size that setting names, the plan says why it cannot be cut further, and the owner decides. A size counts each check with its setup; tests have been about 70 % of a part in agent-review.nvim, and estimates have run low in the projects this loop came from (background below).
- <a id="rule.checkcanrun"></a>**rule.checkcanrun:** A planned check is read against the rules of what it drives before the plan goes out, so it is not one that cannot run (background: step 5).
- <a id="rule.newroottab"></a>**rule.newroottab:** A new plan for an issue that already has a plan doc is a new root tab in that doc, after the old root and linked from its byline.
- <a id="rule.waiveddoc"></a>**rule.waiveddoc:** A waived plan doc moves the plan into the chat, written as the doc would hold it. It waives nothing else: choices asked, a fresh review, an explicit yes, a build review against it. A waived doc does not mean the work should be done as fast as possible.
- <a id="rule.livecheck"></a>**rule.livecheck:** A bug fix's plan proposes a live check ([adapter.livecheck](#adapter.livecheck)), before and after: the failure seen with the old code, gone with the new. A plan that would skip it asks that as a question, with a recommendation. A live check writes only what the owner names, and can make its own case where none exists.
- <a id="rule.foldcost"></a>**rule.foldcost:** Every suggestion of a new issue - a plan question, a reply, a finding - says how complex folding it in would be, in the first draft. A follow-up that is researched and cheap is offered for folding, with its cost ([rule.ownfinding](#rule.ownfinding)), rather than filed.
- <a id="rule.tracereadings"></a>**rule.tracereadings:** Before offering readings of a rule, trace how the value it reads is built, from the code and the data, and have a fresh agent derive the readings from the code, not from yours.
- <a id="rule.wholesuite"></a>**rule.wholesuite:** A plan that says which existing checks a change breaks has run the whole suite on its prototype, not one test file.
- <a id="rule.keys"></a>**rule.keys:** Plans, issues, comments and a project's local workflow name every rule, setting, adapter, decision and question by its key, never by a number alone, as a number does not say which file it is in: a link where the document holds the key's definition or reaches it in a file of the same repository, and code elsewhere. A key is lower-case words and numbers joined by dots, the most general part first, its first word saying what it names, each word run together with no space or hyphen, such as `rule.commitsize`, `localrule.4.defaultbranch`, `setting.commitsize` or `issue1.decision.15`; it is given when the thing is written and is never changed or reused; a removed rule keeps its key, marked retired. A rule opens with an anchor of its key, then the key in bold with a colon - `<a id="rule.commitsize"></a>**rule.commitsize:**` - and not with a heading, as GitHub drops the dots from a heading's anchor.

## 3. Plan review

- <a id="rule.planreview"></a>**rule.planreview:** Written in a later commit of #3.
- <a id="rule.splitreview"></a>**rule.splitreview:** Written in a later commit of #3.
- <a id="rule.surveyfindings"></a>**rule.surveyfindings:** Written in a later commit of #3.
- <a id="rule.newlyallows"></a>**rule.newlyallows:** Written in a later commit of #3.
- <a id="rule.researchfirst"></a>**rule.researchfirst:** Written in a later commit of #3.
- <a id="rule.conditions"></a>**rule.conditions:** Written in a later commit of #3.
- <a id="rule.oneplanreview"></a>**rule.oneplanreview:** Written in a later commit of #3.
- <a id="rule.sortfindings"></a>**rule.sortfindings:** Written in a later commit of #3.

## 4. The owner's round

- <a id="rule.explicityes"></a>**rule.explicityes:** Written in a later commit of #3.
- <a id="rule.readall"></a>**rule.readall:** Written in a later commit of #3.
- <a id="rule.editinplace"></a>**rule.editinplace:** Written in a later commit of #3.
- <a id="rule.answersnotyes"></a>**rule.answersnotyes:** Written in a later commit of #3.
- <a id="rule.foundlater"></a>**rule.foundlater:** Written in a later commit of #3.
- <a id="rule.shortanswers"></a>**rule.shortanswers:** Written in a later commit of #3.

## 5. Post, then build

- <a id="rule.finaltab"></a>**rule.finaltab:** Written in a later commit of #3.
- <a id="rule.cleanfinal"></a>**rule.cleanfinal:** Written in a later commit of #3.
- <a id="rule.postfirst"></a>**rule.postfirst:** Written in a later commit of #3.
- <a id="rule.publictext"></a>**rule.publictext:** Written in a later commit of #3.
- <a id="rule.dependsfirst"></a>**rule.dependsfirst:** Written in a later commit of #3.
- <a id="rule.posting"></a>**rule.posting:** Written in a later commit of #3.
- <a id="rule.onecommit"></a>**rule.onecommit:** Written in a later commit of #3.
- <a id="rule.approvedcheck"></a>**rule.approvedcheck:** Written in a later commit of #3.
- <a id="rule.samefault"></a>**rule.samefault:** Written in a later commit of #3.
- <a id="rule.roundcommits"></a>**rule.roundcommits:** Written in a later commit of #3.
- <a id="rule.secondcomment"></a>**rule.secondcomment:** Written in a later commit of #3.
- <a id="rule.away"></a>**rule.away:** Written in a later commit of #3.
- <a id="rule.agreedfirst"></a>**rule.agreedfirst:** Written in a later commit of #3.
- <a id="rule.livebefore"></a>**rule.livebefore:** Written in a later commit of #3.
- <a id="rule.notcovered"></a>**rule.notcovered:** Written in a later commit of #3.
- <a id="rule.factual"></a>**rule.factual:** Written in a later commit of #3.
- <a id="rule.ownercheck"></a>**rule.ownercheck:** Written in a later commit of #3.
- <a id="rule.asplanned"></a>**rule.asplanned:** Written in a later commit of #3.
- <a id="rule.samesession"></a>**rule.samesession:** Written in a later commit of #3.

## 6. Prepare the commit

- <a id="rule.testrun"></a>**rule.testrun:** Written in a later commit of #3.
- <a id="rule.version"></a>**rule.version:** Written in a later commit of #3.
- <a id="rule.message"></a>**rule.message:** Written in a later commit of #3.
- <a id="rule.sizeatask"></a>**rule.sizeatask:** Written in a later commit of #3.
- <a id="rule.moveapart"></a>**rule.moveapart:** Written in a later commit of #3.
- <a id="rule.stagebypath"></a>**rule.stagebypath:** Written in a later commit of #3.
- <a id="rule.identity"></a>**rule.identity:** Written in a later commit of #3.
- <a id="rule.noattribution"></a>**rule.noattribution:** Written in a later commit of #3.
- <a id="rule.onlyforme"></a>**rule.onlyforme:** Written in a later commit of #3.
- <a id="rule.temporary"></a>**rule.temporary:** Written in a later commit of #3.
- <a id="rule.quotewhole"></a>**rule.quotewhole:** Written in a later commit of #3.
- <a id="rule.messagepublic"></a>**rule.messagepublic:** Written in a later commit of #3.
- <a id="rule.nostash"></a>**rule.nostash:** Written in a later commit of #3.
- <a id="rule.breaks"></a>**rule.breaks:** Written in a later commit of #3.
- <a id="rule.cuttrees"></a>**rule.cuttrees:** Written in a later commit of #3.
- <a id="rule.treesfolder"></a>**rule.treesfolder:** Written in a later commit of #3.

## 7. Build review

- <a id="rule.buildreview"></a>**rule.buildreview:** Written in a later commit of #3.
- <a id="rule.splitbuild"></a>**rule.splitbuild:** Written in a later commit of #3.
- <a id="rule.newagent"></a>**rule.newagent:** Written in a later commit of #3.
- <a id="rule.reviewbreaks"></a>**rule.reviewbreaks:** Written in a later commit of #3.
- <a id="rule.fixsame"></a>**rule.fixsame:** Written in a later commit of #3.
- <a id="rule.onebuildreview"></a>**rule.onebuildreview:** Written in a later commit of #3.
- <a id="rule.waivereview"></a>**rule.waivereview:** Written in a later commit of #3.
- <a id="rule.namebreaks"></a>**rule.namebreaks:** Written in a later commit of #3.
- <a id="rule.groupreviews"></a>**rule.groupreviews:** Written in a later commit of #3.
- <a id="rule.offlinecopy"></a>**rule.offlinecopy:** Written in a later commit of #3.

## 8. The owner's review

- <a id="rule.ownerreview"></a>**rule.ownerreview:** Written in a later commit of #3.
- <a id="rule.startreview"></a>**rule.startreview:** Written in a later commit of #3.
- <a id="rule.replyeach"></a>**rule.replyeach:** Written in a later commit of #3.
- <a id="rule.finishnotyes"></a>**rule.finishnotyes:** Written in a later commit of #3.
- <a id="rule.commitonyes"></a>**rule.commitonyes:** Written in a later commit of #3.

## 9. After the last commit

- <a id="rule.push"></a>**rule.push:** Written in a later commit of #3.
- <a id="rule.release"></a>**rule.release:** Written in a later commit of #3.
- <a id="rule.learnings"></a>**rule.learnings:** Written in a later commit of #3.
- <a id="rule.loopchange"></a>**rule.loopchange:** Written in a later commit of #3.

## A. Agents in the loop

- <a id="rule.splitagents"></a>**rule.splitagents:** Written in a later commit of #3.
- <a id="rule.agentcost"></a>**rule.agentcost:** Written in a later commit of #3.
- <a id="rule.ownfolder"></a>**rule.ownfolder:** Written in a later commit of #3.
- <a id="rule.savereport"></a>**rule.savereport:** Written in a later commit of #3.
- <a id="rule.defensive"></a>**rule.defensive:** Written in a later commit of #3.
- <a id="rule.timelimit"></a>**rule.timelimit:** Written in a later commit of #3.
- <a id="rule.runclaim"></a>**rule.runclaim:** Written in a later commit of #3.

## Settings and adapters

- <a id="adapter.testrun"></a>**adapter.testrun:** The project's full test run: the command that runs every suite, on every version the project supports, and how its result is read.
- <a id="adapter.review"></a>**adapter.review:** The tool the owner reviews a prepared commit in: how the agent starts a review, checks what it shows against the staged diff, waits, and answers each comment.
- <a id="adapter.livecheck"></a>**adapter.livecheck:** How the project runs a bug fix's live check: what is started, where the failure is seen before the fix and gone after it.
- <a id="setting.labels"></a>**setting.labels:** The issue labels the rules name: a new issue's types and areas; the two the owner places an issue with, one for the next release's work and one for the shortlist for the weeks after; and the two an issue that does not reproduce gets.
- <a id="setting.platforms"></a>**setting.platforms:** What the project runs on and keeps working on - the versions, programs and agents it supports - each a cost a plan weighs and a measure of how complex a change is.
- <a id="setting.commitsize"></a>**setting.commitsize:** The size a planned commit aims for, tests included, and the size past which the plan says why it cannot be cut further.
