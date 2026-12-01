<!-- reverse-ponytail core 0.1.0 -->

# The loop: from an issue to a commit

Every change goes through these steps, in this order. Each step's rules come first, each a short line named by a key; under them, "Where these come from" keeps what each rule was learned from: the bullets that stood in model-manager's `AGENTS.md`, then entries written from an agent's notes and another project's file, the cases agent-review.nvim learned its own rules from, and what the owner established, each written as a statement. Read the rules; read a background when a rule's edge is unclear.

**The plan doc** is a Claude Doc when the work is in Claude Code, and a ChatGPT Page when it is in Codex ([rule.plandoc](#rule.plandoc)). Every rule or background below that names the plan doc or a Claude Doc means either. Where one names a tab, a revision or an export, that is how a Claude Doc does it; a ChatGPT Page does the same by its own means.

The rest - the code, its data and its tests, versions, branches, the facts learned the hard way - is in the project's own files: its `AGENTS.md` or `CLAUDE.md`, and its local workflow, `.reverse-ponytail/WORKFLOW.md`. A change to the loop is made in that local workflow, or in this file in reverse-ponytail itself, never in memory ([rule.loopchange](#rule.loopchange)).

This loop was combined from two projects' workflows: sd-webui-forge-model-manager's, where most of its rules were learned, and agent-review.nvim's, which took that loop whole on 2026-11-26 and added what only it needed. When agent-review.nvim took that loop, where its earlier rules and model-manager's disagreed, model-manager's were kept.

*The backgrounds.* Under each step's "Where these come from", the first group of bullets is as it stood in sd-webui-forge-model-manager's root `AGENTS.md` until 2026-11-26. "This file" in one is that file. A section named in quotes with no file is one of its sections; "How to work here", "Asking, and changing", "Commits, pushes and issues", "Getting it right", "Conventions" and "Proving a change" are where these bullets stood there. An issue number with no repository's name, in a background from model-manager, is sd-webui-forge-model-manager's.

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

- <a id="rule.issuefirst"></a>**rule.issuefirst:** Written in a later commit of #3.
- <a id="rule.searchfirst"></a>**rule.searchfirst:** Written in a later commit of #3.
- <a id="rule.related"></a>**rule.related:** Written in a later commit of #3.
- <a id="rule.oneatatime"></a>**rule.oneatatime:** Written in a later commit of #3.
- <a id="rule.midtask"></a>**rule.midtask:** Written in a later commit of #3.
- <a id="rule.labels"></a>**rule.labels:** Written in a later commit of #3.
- <a id="rule.issuetext"></a>**rule.issuetext:** Written in a later commit of #3.
- <a id="rule.noreproduce"></a>**rule.noreproduce:** Written in a later commit of #3.
- <a id="rule.onereading"></a>**rule.onereading:** Written in a later commit of #3.

## 2. Write the plan

- <a id="rule.askfirst"></a>**rule.askfirst:** Written in a later commit of #3.
- <a id="rule.approvedplan"></a>**rule.approvedplan:** Written in a later commit of #3.
- <a id="rule.plancontents"></a>**rule.plancontents:** Written in a later commit of #3.
- <a id="rule.settingchange"></a>**rule.settingchange:** Written in a later commit of #3.
- <a id="rule.plandoc"></a>**rule.plandoc:** Written in a later commit of #3.
- <a id="rule.plainwords"></a>**rule.plainwords:** Written in a later commit of #3.
- <a id="rule.headings"></a>**rule.headings:** Written in a later commit of #3.
- <a id="rule.diagram"></a>**rule.diagram:** Written in a later commit of #3.
- <a id="rule.mockup"></a>**rule.mockup:** Written in a later commit of #3.
- <a id="rule.forandagainst"></a>**rule.forandagainst:** Written in a later commit of #3.
- <a id="rule.questions"></a>**rule.questions:** Written in a later commit of #3.
- <a id="rule.removal"></a>**rule.removal:** Written in a later commit of #3.
- <a id="rule.scope"></a>**rule.scope:** Written in a later commit of #3.
- <a id="rule.ownfinding"></a>**rule.ownfinding:** Written in a later commit of #3.
- <a id="rule.unchanged"></a>**rule.unchanged:** Written in a later commit of #3.
- <a id="rule.sharedhelper"></a>**rule.sharedhelper:** Written in a later commit of #3.
- <a id="rule.removesearch"></a>**rule.removesearch:** Written in a later commit of #3.
- <a id="rule.commitsize"></a>**rule.commitsize:** Written in a later commit of #3.
- <a id="rule.checkcanrun"></a>**rule.checkcanrun:** Written in a later commit of #3.
- <a id="rule.newroottab"></a>**rule.newroottab:** Written in a later commit of #3.
- <a id="rule.waiveddoc"></a>**rule.waiveddoc:** Written in a later commit of #3.
- <a id="rule.livecheck"></a>**rule.livecheck:** Written in a later commit of #3.
- <a id="rule.foldcost"></a>**rule.foldcost:** Written in a later commit of #3.
- <a id="rule.tracereadings"></a>**rule.tracereadings:** Written in a later commit of #3.
- <a id="rule.wholesuite"></a>**rule.wholesuite:** Written in a later commit of #3.
- <a id="rule.keys"></a>**rule.keys:** Written in a later commit of #3.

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
