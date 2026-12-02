<!-- reverse-ponytail core 0.1.0 -->

# The loop: from an issue to a commit

Every change goes through these steps, in this order. Each step's rules come first, each a short line named by a key; under them, "Where these come from" keeps what each rule was learned from: the bullets that stood in model-manager's `AGENTS.md`, then entries written from an agent's notes and another project's file, the cases agent-review.nvim learned its own rules from, and what the owner established, each written as a statement. Read the rules; read a background when a rule's edge is unclear.

**The plan doc** is a Claude Doc when the work is in Claude Code, and a ChatGPT Page when it is in Codex ([rule.plandoc](#rule.plandoc)). Every rule or background below that names the plan doc or a Claude Doc means either. Where one names a tab, a revision or an export, that is how a Claude Doc does it; a ChatGPT Page does the same by its own means.

The rest - the code, its data and its tests, versions, branches, the facts learned the hard way - is in the project's own files: its `AGENTS.md` or `CLAUDE.md`, and its local workflow, `.reverse-ponytail/WORKFLOW.md`. A change to the loop is made in that local workflow, or in this file in reverse-ponytail itself, never in memory ([rule.loopchange](#rule.loopchange)).

This loop was combined from two projects' workflows: sd-webui-forge-model-manager's, where most of its rules were learned, and agent-review.nvim's, which took that loop whole on 2026-11-26 and added what only it needed. When agent-review.nvim took that loop, where its earlier rules and model-manager's disagreed, model-manager's were kept.

*The backgrounds.* Under each step's "Where these come from", the bullets before the first note naming another origin are as they stood in sd-webui-forge-model-manager's root `AGENTS.md` until 2026-11-26, with rule numbers written as keys and the owner's words as statements. "This file" in one is that file. A section named in quotes with no file is one of its sections; "How to work here", "Asking, and changing", "Commits, pushes and issues", "Getting it right", "Conventions" and "Proving a change" are where these bullets stood there. An issue number with no repository's name, in a background from model-manager, is sd-webui-forge-model-manager's.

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

- **An issue whose gain another open issue takes is planned with it.** Before a plan's first draft, the open issues on the same path are read, the issue's own "Related issues" first. Each part's gain is weighed with the agreed follow-ups done, and the smallest change is tried on a prototype before a larger one is designed. #433's plan agreed #407 next in question 1, and went 13 rounds, six reviews and 1,134,565 tokens on hash columns, an object for the image's side and a kept list that #407 mostly made unnecessary. A side agent said so, and the owner judged those rounds wasted time and said sd-webui-forge-model-manager#433 and sd-webui-forge-model-manager#407 should have been planned as one. One lookup wrapped around unchanged code took a press of 365 checkpoints from 7.6 s to 0.2 s (2026-11-24).

*Backs [rule.searchfirst](#rule.searchfirst).*

- **A finding goes on the issue that already holds it.** Before an issue is drafted, every issue's title and body is searched, and the history's "Fixes #N", unpushed commits included. Of the 2026-10-21 stress test's eight drafts, three belonged to existing issues (#297, #207, and a case #309 listed itself), and #309 had an unpushed "Fixes #309": a comment there would land on an issue about to close. The owner had to ask both times.

*Backs [rule.labels](#rule.labels), [rule.noreproduce](#rule.noreproduce).*

- **The backlog is GitHub's open issues, each with a type (`bug`, `enhancement` or `code-refactor`) and an area.** `next` marks the work planned for the next release, about ten issues mixing bug fixes with changes a user sees; `backlog` the shortlist for the weeks after; an open issue with neither waits for later. Issues planned together are sub-issues of one parent issue. A new issue gets a type and an area, and `next` or `backlog` only when the owner places it: until 2026-11-26 `backlog` went on every issue the owner opened, 92 of 114 open issues carried it, and it said nothing. An issue that does not reproduce, or works again with no commit shown to fix it, is not closed: it gets a comment - what was tested, on which version, what would settle it - and the labels `investigate` and `low-priority`.

*From the agent's notes, brought here on 2026-11-26:*

- **[rule.oneatatime](#rule.oneatatime): issues grouped together still come one at a time.** On 2026-10-08 one plan covered #195 and #196, grouped as "handled together". The owner said a group only means the issues come one after another: each is planned, built and committed on its own. Two go in one plan only when doing them together is clearly faster, and the plan says why.

- **[rule.midtask](#rule.midtask): an issue asked for mid-task is filed at once.** During sd-webui-forge-model-manager#434 (2026-11-24) the owner asked for issues mid-task twice, the second time for issues and no other work, and took each of sd-webui-forge-model-manager#437 to sd-webui-forge-model-manager#440 as filed, with no plan and no text shown first. The open issues are searched first and only the half that is new is filed, naming the one that holds the rest (#440's Hidden state beside #361's rating). A word with two meanings goes under "To decide" and is asked in the reply (sd-webui-forge-model-manager#439's term for a checkpoint's kind, read as its base model). The reply gives the link and the reading taken; then the work goes on.

- **[rule.issuetext](#rule.issuetext): an issue lets someone take it up without redoing the work.** The first drafts of sd-webui-forge-model-manager#306 to sd-webui-forge-model-manager#313 listed findings and ids only, and on 2026-10-19 the owner sent them back: a short issue draft still keeps every finding's information. Gathering the missing parts changed three findings: Forge's DPM++ 2M fallback, the existing missing-file notice, and a 948-image case behind one odd image. An issue carries what the user sees; why, with the code by file, function and line, ours and Forge's; every case seen, by the shape of its data and the values on each side; how many cases one library has, counted read-only; how to see it, with a made-up example; what a fix touches; what is not yet known or was not tried. No image, model or version from the owner's library by id, name or file ([rule.publictext](#rule.publictext)): an earlier note said "image ids as plain numbers", sd-webui-forge-model-manager#309 and sd-webui-forge-model-manager#331 carry ids, and the owner questioned the image ids in a 2026-11-02 draft. Before a draft is shown, each section is checked to be there, what was seen is told apart from what was counted or read from code, and the draft is searched for ids.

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

### Where these come from

*Backs [rule.askfirst](#rule.askfirst).*

- **Do not make code changes unless asked.** Suggest improvements only when invited to. Ask before changing anything, and say what you are about to change.

*Backs [rule.approvedplan](#rule.approvedplan), [rule.plancontents](#rule.plancontents), [rule.settingchange](#rule.settingchange), [rule.questions](#rule.questions), [rule.answersnotyes](#rule.answersnotyes), [rule.foundlater](#rule.foundlater).*

- **No change without an approved plan. This is a hard rule.** An ask to start on an issue asks for a plan, not for code, and an issue's own "What" is not one. A plan is not a list of steps. It says where each thing lives and how it is stored; what each change does, function by function, before and after; the alternatives, with their pros and cons side by side; what is old and what this work makes new; what it costs - a migration, the other WebUI, the live database; how it is tested, each check failing on the old code first; the commits it lands as, in build order ("Commits, pushes and issues"); and the version of each. A plan that adds a setting says what changing it does to work already under way - running, paused, queued: sd-webui-forge-model-manager#282's added a connections setting with no answer, and the owner asked what a change to either setting would do to a download running or paused (2026-10-17). Each choice goes to the owner as a numbered question with a recommendation. Code starts on an explicit yes to that plan, and anything found later that changes it goes back as a plan. Answered questions are not that yes: the answers go into the doc, in one write, then the owner is asked, in one message, to post the doc on its issue and to start building. sd-webui-forge-model-manager#279 (0.59.3) was built the turn its answers came, and the owner asked why posting and building had not been asked for first (2026-10-15). #287's build changed a rule mid-way - a paused queue no longer stopped a compact - and said so only in the report after building; a side agent flagged it, and the owner was asked then (2026-10-16). #187 was implemented straight from a survey and undone; its next plan, seven steps, was sent back for having no storage, no alternatives and no pros and cons (2026-10-06).

*Backs [rule.plandoc](#rule.plandoc), [rule.readall](#rule.readall).*

- **A plan is a Claude Doc, and the doc is the plan.** It is written there for the owner to read and comment on. Whenever the owner says they responded in it - in any words, a yes to every question included - read the doc and every comment thread since the last read before doing anything, and compare it with what they said in chat. Other sessions answer comments and edit sections. #136's Restart WebUI offer was added to its plan that way and approved; 0.54.1 was built from an older read without it, and 0.54.2 followed (2026-10-08).

*Backs [rule.waiveddoc](#rule.waiveddoc).*

- **A waived plan doc moves the plan into the chat; it waives nothing else.** The owner made clear that no doc meant only that everything is discussed in the chat (2026-11-13). The plan is written in the conversation as the doc would hold it - where, before and after, the alternatives side by side, the checks, the version - each choice a numbered question with a recommendation. A fresh agent reads it, code starts on an explicit yes, and the build is read against it before the commit, as for any plan. #398's doc was waived and the fix built in the same turn. Two choices were made without asking: "contains" was read as "any ticked level", from the code's comments, and the box with nothing ticked was made to say "All". A side agent then found that PG alone would show models rated up to XXX. A fresh read found a third reading the build had missed, and that the rule had changed three times before with no decision recorded. The owner had it undone and the findings posted on the issue: the setting was too sensitive for a change made without asking, and a waived doc is no request for speed.

*Backs [rule.plainwords](#rule.plainwords).*

- **A plan doc says what before it says where.** Technical, but not overdone: what a part does in plain words first, its code name after - or in a closing "Code:" line. More than a few terms of the codebase get a "Words this plan uses" table at the top. An action is named as the page shows it ("Sync from the dialog, scope results"), not by the function it calls; a mechanism is told as a short story - what happens, the moment it goes wrong, how likely; tests are situations, each new or a guard. `file:line` stays only where it helps look something up. The #195 plan, in chat, read as if steps were missing; #200's doc, rewritten so, became the rule (2026-10-08). Each part opens with an italic "In short:" line or two, the part in plain words; the owner reads those first, and the full text where one is not enough. They are written in the same write as the part, and left out of the Final tab. A separate short tab drifts from the plan, and a margin comment comes loose when a round rewrites its part (#408, 2026-11-09).

*Backs [rule.mockup](#rule.mockup).*

- **A plan that adds a window says what it shows and what each control does.** sd-webui-forge-model-manager#241's review window was named in passing; the owner pointed out that how it would look, what it would hold and what a user could do with it had never been explained. Its next round added a mock-up, what each row holds, what each control does, and what the window shows while it works and after (2026-10-29).

*Backs [rule.forandagainst](#rule.forandagainst).*

- **A suggestion argues both sides, and says how big a change it is.** Every suggestion in a doc - an option recommended, an idea for scope, a question's recommendation - gets a table of its own: the points for it in one column, the points against it in the other. And, wherever it can be judged, how complex the change is. Lines of code are one measure, not the measure: the files and shared modules it touches, new state or storage (a setting, a column, a migration), new moving parts (a thread, a stream, a queue), what else runs through the code it changes, the tests it needs, both WebUIs. #214's on-site-only plan recommended remembering Civitai's answer for five minutes with neither, and the owner had to ask how complex it was (2026-10-10).

*Backs [rule.removal](#rule.removal).*

- **A recommendation that drops something the owner asked for is asked as a removal.** The question names it, says the owner asked for it, and asks keep or drop; a yes to the larger choice is not that answer. Size is shown as cost, never as the reason. #232's round 3 recommended filling Civitai images "only where shown and sent", which dropped the notice's Fill button the owner had chosen in round 2; the removal was said only in the round line and in a note on question 2. It was built, and the owner found it while testing: they had never knowingly removed the notice, and a line count is a guideline, not what decides a feature (2026-11-19).

*Backs [rule.scope](#rule.scope).*

- **Scope is the owner's.** Asked about a shared part and how code would reach it, show the code shape before changing anything; R29 was narrowed twice that way, to what is actually shared. A behaviour change found inside a refactor becomes its own issue unless the owner folds it in.

*Backs [rule.ownfinding](#rule.ownfinding), [rule.samefault](#rule.samefault).*

- **A plan stays on its own finding.** Something a reviewer or a side agent raises beyond it goes to the owner as a question of its own, with its cost, before it enters the plan. S1 (cross-site requests) folded in DNS rebinding unasked in round 1; it became rounds 2 to 5 and 2 of its 4 commits, each round finding a hole after building, and still only "made harder" - the owner judged it a chase with no end (2026-11-10). Its other side: a case of the same fault found while building is this issue's, not a follow-up's. sd-webui-forge-model-manager#393's build found two more cases of its bug - a Neo X/Y/Z cell naming the selected checkpoint, a Several row on it - and the ask proposed an issue for them; the owner ruled that work on an issue fixes its problems instead of yielding new issues, and that whatever concerns the issue's own subject is handled within it. They became a plan round and a second commit, 0.80.3 (2026-11-17).

*Backs [rule.unchanged](#rule.unchanged).*

- **"Unchanged" in a plan means byte for byte.** #259's plan kept Classic's reads unchanged: the fallback while Single pass is alpha. While building, three were moved into helpers Single pass shared; a side agent caught it, and the owner had them put back - a fault in shared code would have broken the fallback too (2026-10-14).

*Backs [rule.sharedhelper](#rule.sharedhelper).*

- **A plan that moves an existing function's steps into a shared helper names the checks that already cover each path it moves**, and adds a guard, run on the old code, for a path none covers. sd-webui-forge-model-manager#357's commit 4 moved the settings window's Save into `postSettings`, and the owner asked whether it had been checked against the existing tests, and whether any covered that logic. A successful save had five checks and the re-judging notice four; a refused one had none. The guard written then found an older fault: the "Not saved:" line drawn over at once, since the window's first version (2026-11-17). #3's 0.84.6 moved the steps that put a file into the VAE / Text Encoder box into a helper its new branch shares, and the plan said neither. A side agent flagged it, and the owner asked for the move to be explained, not undone, and for the existing behaviour to be shown unharmed. Reading the move found the box's input looked up before the removals, not after; it was put back, with a guard. Each moved step was broken against the suites as they stood before the change, not the change's own, whose new guards would mask a break: 3 of 16 breaks passed, and guards were added for the two that could matter. Old and new code, driven through 240 random Sends in the suite's stand-in, gave the same results. Where a person's change came at the same moment, two runs of the old code differed from each other as much (2026-11-25).

*Backs [rule.removesearch](#rule.removesearch).*

- **A plan that removes something - a route, a function, a setting - searches the AGENTS.md files and the memory notes for it too.** #369's plan removed `/model-manager/sync/new-files`, which the root's 7880 rule called before every live sync; it was found while building, and went back as a question (2026-10-30).

*From the agent's notes, brought here on 2026-11-26:*

- **[rule.plandoc](#rule.plandoc): chat gets the link; the doc gets the comments.** Every plan goes into the doc, opened for the owner, and the owner's comments are taken there, each answered in its own thread; chat gets a short line and the link. The sd-webui-forge-model-manager#195 plan, written in chat, read to the owner as if information was missing between its parts; plans have gone into a doc since (2026-10-08).

- **[rule.headings](#rule.headings): plans short, in the usual headings.** #311's plan had nine sections, a long words table and many tables of tables. Starting sd-webui-forge-model-manager#326's plan, the owner asked for it short: plans had grown far too long, and were to stay on point without losing data (2026-10-20). Of the stress test 2 doc, written as four short sections, the owner preferred the earlier docs' layout, each section's content made shorter in place (2026-10-21); it was rewritten in the 2026-10-19 doc's headings. Each section leads with the change, one table per point where possible, a words table only for terms the reader would not know, questions last with a compact for and against each. Every number and case still goes in: repetition and restating are cut, not data.

- **[rule.diagram](#rule.diagram): a change to how something decides is drawn, old and new.** On sd-webui-forge-model-manager#323 (2026-10-27), after reading the plan's before and after tables, the owner asked for a diagram of the old logic and the new. The drawing goes in the doc at the top of "What changes", checked with a screenshot. GitHub cannot show it, so the Final tab carries the same as two mermaid flowcharts (labels in double quotes, `<br/>` for line breaks, single quotes inside). On #425 (2026-11-14) "should I draw a timeline?" went in as a plan question; the owner did not understand it ([rule.questions](#rule.questions)). A race or a timing change counts too: #425's drew refreshes as bars and asks as dots, old against new.

- **[rule.mockup](#rule.mockup): a mock-up the owner can press.** sd-webui-forge-model-manager#443's first mock-up was a headless Edge picture of four variants; the owner asked for an artifact they could interact with. They then picked from the artifact's switches, and asked for the next choice there too. Its stylesheets are the ones a running WebUI serves (7870's) - its `assets/index-*.css` from the page's links, `/theme.css`, the WebUI's and every extension's `style.css`, fetched with Windows' `curl.exe` - beside the working tree's `style.css`, published with the page. The kit is `tests/work/i443/build_artifact.py`. Links in the viewer are plain `<a target=_blank>`: `window.open` is blocked there, and the viewer resizes its frame, so a menu that closes on resize is kept open in the mock.

- **[rule.forandagainst](#rule.forandagainst): a proposal says what a new thing is, before its costs.** On sd-webui-forge-model-manager#231 (2026-10-11) the owner had to ask what a proposed per-request table would hold, and, of the group ids in a plan, what they meant and what they did for the issue. The for-and-against tables themselves came from sd-webui-forge-model-manager#214 (2026-10-10, under [rule.forandagainst](#rule.forandagainst) above), after the owner asked how complex its implementation was.

- **[rule.questions](#rule.questions): questions are design decisions.** On #425 (2026-11-14) question 4 asked "A drawn timeline of the race, old against new, at the top of What and why?", recommending no. The owner did not understand it, asked whether it proposed an image in the doc, and then ruled that the section holds design decisions: such questions may still be asked, but drawing the image would likely have cost less than the owner's time spent decoding the question. Drawing it took a few calls. Before a question goes into a plan, ask whether it changes what is built or how; if not, and it costs minutes, it is done in the draft and the round's line says so. A question that stays stands on its own: what is asked about, and where it would go.

- **[rule.commitsize](#rule.commitsize): a size counts each check with its setup.** #390's commit 1 (2026-11-12) was planned at about 550 lines and came to about 940 - 409 lines of code, 526 of tests - as each held-file situation needed its own setup.

- **[rule.newroottab](#rule.newroottab): a new plan is a new root tab.** On sd-webui-forge-model-manager#240 (2026-10-13), asked for a new plan, the agent made a "brand new plan doc"; the owner stopped it: a new plan meant a new root tab, not a new doc. The new root tab goes after the old root and is linked from the old root's byline.

- **[rule.livecheck](#rule.livecheck), [rule.notcovered](#rule.notcovered): a bug fix is seen broken, then fixed, on a real install.** On #266 (2026-10-14) the plan recommended suites only, as a live Send writes. The owner answered in the plan doc with an image and a version to use (left out here, [rule.publictext](#rule.publictext)), asking for it to be downloaded and seen broken on 7880 before the fix and working after. It was done through the Civitai Browser's own Download; the old code threw, the new disabled Send. A suite proves the code path; the owner wants the real failure seen gone. Downloads and other writes are made only as the owner names them. On sd-webui-forge-model-manager#389 (2026-11-11), asked for the last commit (0.78.5) with its planned live check still to run, the owner had the check run first. On #391 (2026-11-18) the plan stated "No live WebUI check" as a fact in its Checks, not among the questions, so the owner's answers never covered it; a side agent flagged it, and the owner chose one before commit 2. A live check can make its own case where the live data has none: a WebUI pointed at a copied backup, a failure put in by a temporary hook.

- **[rule.foldcost](#rule.foldcost): a suggested issue says how complex folding it in would be.** On sd-webui-forge-model-manager#388 (2026-11-11) four out-of-scope findings were recommended as issues of their own; the owner asked of each how complex folding it in would be, and ruled that one, cheap and already researched, be done now rather than added to the queue. All four were folded on the owner's word; a fold that grows a commit past about 600 lines is a commit of its own (sd-webui-forge-model-manager#388's 0.77.12). On sd-webui-forge-model-manager#409 (2026-11-19) the owner asked again how complex folding was, and for a correct name, and both were folded; default values needed no issue, to be added if a user asked for them. On sd-webui-forge-model-manager#3 (2026-11-25) the owner asked the same and made it standing: a suggested new issue always says how complex folding it in would be. Each item's fold cost - lines, files, tests, where it lands - stands beside it, researched before "its own issue" is recommended. Nothing enters a plan without asking ([rule.ownfinding](#rule.ownfinding)). On sd-webui-forge-model-manager#453 (2026-11-27) a fold's size went to the owner as "at a rough guess about 30 to 40 lines of code plus checks; I haven't planned it yet"; the owner asked how complex the change was. Read, it was about 15 to 25 lines over four files; built, after a plan review, 45 lines of code and 204 with its checks. A guess said to be one is still not the researched cost.

- **[rule.tracereadings](#rule.tracereadings): readings of a rule are traced from its value.** On #398 (2026-11-13) two readings of the NSFW filter's unticked mode were offered, both reading the card's level as a set. It is the largest of three numbers, its lower levels partly lost. A third reading (its highest level) and the rule's three earlier changes were found only after the owner said their trust in the judgement had dropped, and asked for the research to be redone and the logic checked a second time, with side agents where useful. A fresh agent, given the code and not the readings, found the same third reading and the history. Each input of the value is traced, its real shapes counted read-only, and every reading listed with what it does to concrete values; then the code, not the readings, goes to a fresh agent before the choice goes to the owner.

*From the owner, on the plan of model-manager's WORKFLOW.md, 2026-11-26:*

- **[rule.plandoc](#rule.plandoc): a plan doc in Claude Code and in Codex.** Of "A plan is a Claude Doc", the owner, on the plan of model-manager's WORKFLOW.md, asked for the Claude Doc to be named for Claude Code and a ChatGPT Page for Codex, and for that to hold through all its rules (2026-11-26). #439's 0.83.0 was planned and built in Codex, its plan in ChatGPT Pages (2026-11-24).

*From agent-review.nvim's WORKFLOW.md, where these were learned: "this repository" in one is agent-review.nvim, and an issue number with no repository's name is agent-review.nvim's.*

- **[rule.commitsize](#rule.commitsize): commit sizes in agent-review.nvim.** Tests were about 70 % of a part (950 of 1,311 lines in 4d and 4e, 414 of 599 in 6a), and estimates ran low: 420 became 642, 550 became 669, 430 became 599. Commit 7, planned at 550 lines, landed as 4,384 in ten commits; its part 7d became 1,166 against 600 (729 of them tests), and 7f 669 against 350. Commit 9 went the other way: planned at 960 lines, it landed as 734 (475 of them tests), its parts 13, 300, 189 and 232 against 30, 300, 280 and 350. Commit 10, planned at 1,470 lines in four parts (300, 320, 550, 300), landed as 1,674 (365, 328, 668, 313), 1,150 of them tests. Commit 11, planned at about 320, 400 and 520 lines, landed as 308, 214 and 426 (184, 123 and 204 of them tests), with a 35-line license commit after it. Commit 12, planned at about 280 and 480 lines, landed as 322 (all of it tests) and 578 (170 of them tests; the help page 401 against about 380). Issue #5, planned at 170 to 220 lines, landed as 130 (97 of them tests).
- **[rule.plandoc](#rule.plandoc), [rule.waiveddoc](#rule.waiveddoc): Codex and the plan doc.** Until 2026-11-26 this repository's AGENTS.md sent every plan made in Codex down the waived-doc path, as Codex cannot write Claude Docs. The loop taken from sd-webui-forge-model-manager plans in a ChatGPT Page there, and its rule was kept.

## 3. Plan review

- <a id="rule.planreview"></a>**rule.planreview:** Every plan round is read by a fresh agent before it goes to the owner: handed the doc, pointed at the code, the project's `AGENTS.md` files and its workflow files (its local workflow, and the core where the project writes it), never the conversation or the author's conclusions. It looks for what the plan assumes without saying.
- <a id="rule.splitreview"></a>**rule.splitreview:** Two or more when one would take over about 7 minutes ([rule.splitagents](#rule.splitagents)), asked first with the cost ([rule.agentcost](#rule.agentcost)). Each gets the doc exported to one file, the files and functions to read, about 30 tool calls, a numbered list for its report, and the contract between the halves.
- <a id="rule.surveyfindings"></a>**rule.surveyfindings:** What it finds is surveyed and dealt with in the round's one write; the message to the owner names it, and the agent's cost.
- <a id="rule.newlyallows"></a>**rule.newlyallows:** A reviewer's fix is read for what it newly allows before it enters the plan. Before code that cleans up, look for not making the thing. When fixes start stacking on fixes, step back and look for the simpler model that removes the need for them.
- <a id="rule.researchfirst"></a>**rule.researchfirst:** A design question that comes up while building, its facts not yet run or read whole, gets one research agent first, then one round.
- <a id="rule.conditions"></a>**rule.conditions:** A condition a reviewer puts on a fix ("this still needs X") goes into the plan with the fix, or the plan says why not and the owner is told.
- <a id="rule.oneplanreview"></a>**rule.oneplanreview:** One review a round, as [rule.onebuildreview](#rule.onebuildreview) says for a commit: its fixes go to the owner, not back to a reviewer.
- <a id="rule.sortfindings"></a>**rule.sortfindings:** A review's findings are sorted before they enter a plan. Everyday faults go in. A rare timing case, or one only a hand-made file reaches, goes on the plan's list of what it does not do, unless its fix is a line or two with no new state; the round says which went where.

### Where these come from

*Backs [rule.planreview](#rule.planreview), [rule.splitreview](#rule.splitreview), [rule.surveyfindings](#rule.surveyfindings).*

- **A plan round is read by a fresh agent before it goes to the owner.** One agent, or two or more by "A sub-task goes to two agents or more where that is faster" below, handed the doc and pointed at the code and the AGENTS.md files - never the conversation, nor the plan's author's conclusions - looks for what the plan assumes without saying. What it finds is surveyed, and dealt with in the round's one write; the message to the owner names it, and the agent's cost. Side agents caught faults only after building: #259's "unchanged" reads moved into shared helpers, v37's check written as a subset, #269's planned check replaced (2026-11-02, after google/elephant-goldfish-model's "goldfish" reviewers; the plugin, which writes plans to local markdown, was not installed). One agent reading the whole plan, every AGENTS.md and the code took 160-235 k tokens, and the owner found that far too slow (2026-11-07). Split, each is handed the doc exported to one file, the files and functions to read, about 30 tool calls, a numbered list for its report, and the contract between the halves - a route's input and answer - so the seam is read from both sides: #406's two took 4 min 20 s and 5 min 53 s (144,551 and 174,344 tokens), 12 findings each.

*Backs [rule.newlyallows](#rule.newlyallows).*

- **A reviewer's fix is read for what it newly allows before it enters the plan.** #388's first plan review asked that the details panel take the grid's fresh copy of the open model after each reload, so a pin pressed on the card and in the panel would agree. It entered the plan, and with it an open count against the race that swap made. While building, a fresh card turned out to name the model's newest version: after a v2 arrived from a sync, Delete would have deleted v2 under a panel showing v1 - the fault #388 fixes. The owner saw patches stacking on patches, and asked why the panel did not just keep the ids of the model, version and file it had open. The panel now keeps the copy it opened, and both mechanisms went (2026-11-11). And on #436 a build review asked that a refused download leave no empty folder behind. The fix removed folders it had made; about 40 lines that ran at the end of every download, it would have deleted a folder link whose drive was away (`model_manager/AGENTS.md`, "The environment"). It was replaced by making the folder later, at the first byte written: nothing is removed. Before code that cleans up, look for not making the thing (2026-11-24).

*From the agent's notes, brought here on 2026-11-26:*

- **[rule.researchfirst](#rule.researchfirst): research before a round on unchecked facts.** On #232's commit 4 (2026-11-19) three rounds of questions rested on claims read from notice texts and partial reads; one was false (Send's notice said "the current choice is kept", and the code empties that slot). The owner saw the rounds circling, and asked that an agent research the facts before anything more was discussed. One research agent then gave the fact base (312 k tokens, 12 min, probes run), and the round built on it was answered as recommended in full. The agent gets the questions, not the conclusions so far, and its report is saved ([rule.savereport](#rule.savereport)).

*From agent-review.nvim's AGENTS.md, and the owner, 2026-11-26:*

- **[rule.newlyallows](#rule.newlyallows), [rule.conditions](#rule.conditions): from agent-review.nvim.** Its AGENTS.md (2026-11-25) holds two rules the plan review of model-manager's WORKFLOW.md took: "When fixes start stacking on fixes, step back and look for the simpler model that removes the need for them", the lesson sd-webui-forge-model-manager#388 learned in model-manager (the patches stacking on patches, above); and "A condition the reviewer puts on a fix ('this still needs X') goes into the plan with it, or the plan says why not and the owner is told."

*From agent-review.nvim's WORKFLOW.md, where these were learned: "this repository" in one is agent-review.nvim, and an issue number with no repository's name is agent-review.nvim's.*

- **[rule.sortfindings](#rule.sortfindings): sorting findings.** On 2026-11-26, commit 9's plan took in every finding of two plan reviews, and grew from 4 parts and about 1,070 lines to 5 parts, about 1,430 lines and 28 checks, mostly for rare cases; the owner had it trimmed back.

## 4. The owner's round

- <a id="rule.explicityes"></a>**rule.explicityes:** A proposal needs an explicit yes. Moving on to something else is not one.
- <a id="rule.readall"></a>**rule.readall:** When the owner says they responded, in any words - a yes to everything, or one word naming the comments - read the doc since your last read and every comment thread before doing anything, and compare it with what they said in chat. Other sessions may have answered comments or edited sections. A revision that jumped past your own writes means someone wrote - the owner or another session - and is read before going on (background: step 2).
- <a id="rule.editinplace"></a>**rule.editinplace:** The doc is edited in place - not struck, boxed or put in a tab; the doc's version history keeps every round. A round's edits go in one write, after the owner's last read: the doc is read since the last revision and its comments listed just before it, only the changed blocks are replaced - never a whole tab - and every answer the owner typed in the doc is carried over. A line under the byline names each round and what prompted it. A round that changes a decision rewords every stale question and draft line in the same write. The plan ends with its questions, numbered, each with its recommendation and, once given, its answer beside it.
- <a id="rule.answersnotyes"></a>**rule.answersnotyes:** Answered questions are not a yes to build. The answers go into the doc in one write, the Final tab is written, then one message asks to post it and to start building (background: step 2).
- <a id="rule.foundlater"></a>**rule.foundlater:** Anything found later that changes the plan goes back as a plan. A rule changed while building goes to the owner when it is found, before building goes on; with the owner away ([rule.away](#rule.away)), it is listed at the end as a question (background: step 2).
- <a id="rule.shortanswers"></a>**rule.shortanswers:** "A" or "Y" on a question with no lettered options, or "AR" on any, means its recommendation; on a question with lettered options a letter means that option; "ar all" answers every open question, the chat's included, as recommended. Short answers in a row ("y y n", "ar ar") go by question order; one "y" to two numbered questions answers the first, so say so and ask the second alone. Say the reading in one line and go on.

### Where these come from

*Backs [rule.explicityes](#rule.explicityes).*

- **A proposal needs an explicit yes.** "Go ahead?" answered by moving on to something else is not one; an implementation started on that was undone.

*Backs [rule.editinplace](#rule.editinplace).*

- **A plan doc is edited in place; each round of changes is one write.** The doc always holds the plan as it stands. What a round changes is changed where it stands - not struck, boxed or put in a tab - and the doc's Version history (its name menu) keeps every round and what it removed. A round's edits go in one update, made after the owner's last read: writes made back to back in one sitting showed as one item in the history, and one made after the owner's read as its own (#262, 2026-10-27). A line under the byline names each round and what prompted it. Three other ways failed: highlights tagged by round, which the owner still found hard to follow and slow to take in (sd-webui-forge-model-manager#214, 2026-10-11); a tab per round, away from the words it changes; coloured boxes in the doc, tables to resize, and changes in a row each a box of their own (sd-webui-forge-model-manager#262, 2026-10-26). The plan always ends with its questions, numbered, each with its recommendation and, once given, its answer beside it, so every open decision is in one place. A round that changes a decision rewords, in the same write, every question and draft line it makes stale: #214 part 6's R4 replaced watched folders with a Sync button, and left "watched folders" in two questions and "Add a folder" in the draft's steps until the owner asked.

*From the agent's notes, brought here on 2026-11-26:*

- **[rule.readall](#rule.readall): the owner answers in the doc, sometimes without a word in chat.** Any words count: a yes to everything, an approval, a word to start building, or anything like it about a doc. #136's lost row, found on 7880 (2026-10-08), is told under [rule.plandoc](#rule.plandoc). On 2026-10-14 the owner answered all six of sd-webui-forge-model-manager#259 Plan 2's questions inline, each with the letter Y, and said nothing in chat; it showed only as a write's revision jumping from 16 to 34. On sd-webui-forge-model-manager#425 (2026-11-14) two one-word replies from the owner, one of them misspelt, each meant "I answered in the doc's comment threads". The doc is read since the last revision (a Claude Doc's `read` with `sinceRev`), what changed is listed, anything the chat and the doc disagree on is flagged, and the build follows the doc.

- **[rule.answersnotyes](#rule.answersnotyes): answers, then the Final tab, then one ask.** On #279 (2026-10-15) the answered questions were taken as the go-ahead, 0.59.3 built at once, and posting asked only at the commit. The owner asked why posting and building had not been asked for first. For sd-webui-forge-model-manager#223 the same day the order had been right: the owner asked for the comment's doc first, then "start building?" was answered yes. On sd-webui-forge-model-manager#355 (2026-10-27) the comment's text went to a scratch file; the owner asked that the Final go in a tab of its own, as it had before. The Final tab holds what is posted, not a round.

- **[rule.shortanswers](#rule.shortanswers): how a short answer reads.** On sd-webui-forge-model-manager#217 (2026-10-16) the owner wrote the letter A on question 4, which had no lettered options; asked which option it meant, the owner replied that every question had been answered. "AR" means as recommended, and on a question with lettered options a letter means that option (#365, 2026-10-29). "ar all" answers every open question as recommended (#427, 2026-11-21). A reply that the answers were in the doc, all as recommended, covered the questions asked in chat in the same message too (sd-webui-forge-model-manager#439, 2026-11-24); to "should I restart it, or will you?" the owner answered with a one-letter "you", read as the agent, said so, and done.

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
