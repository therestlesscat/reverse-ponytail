# Local workflow: reverse-ponytail

Core: none yet. Until #3's last commit, the loop is the interim loop ([localrule.2.interimloop](#localrule.2.interimloop)); from that commit, the root WORKFLOW.md.

## The loop

- <a id="localrule.2.interimloop"></a>**localrule.2.interimloop:** Until #3's last commit, this repository follows agent-review.nvim's WORKFLOW.md at `31d0e70`, kept as the git-ignored `work/interim/WORKFLOW.md`. Where it names agent-review.nvim's own tools, files or branches, the settings below apply in their place. Where it says "this file" or "here" of itself, as in `ar.rule.9.3` and `ar.rule.9.4`, this local workflow is meant: a lesson, or a change to the loop, is written here. Where it names `AGENTS.md` as the place for how the code works (`ar.rule.9.3`), this local workflow is meant too, as Claude Code does not load `AGENTS.md` here.

### Where these come from

- **[localrule.2.interimloop](#localrule.2.interimloop): the interim loop.** `issue1.decision.17`: until the core exists, agent-review.nvim's WORKFLOW.md at `31d0e70`, already written for a plugin used by both agents, governs this repository. It is kept git-ignored, so its background quotes stay out of this repository; and as the copy is made again from its pin, a lesson written into it would be lost, so lessons come here.

## Settings

- Repository: the GitHub repository `origin` points at. `origin` uses an SSH host alias, which the Windows `gh.exe` cannot resolve, so each `gh` command is given `--repo` with the owner and name read from `git remote get-url origin` when it runs.
- Posting account: the account that owns the repository `origin` points at, confirmed with `gh auth status` before anything is posted, in place of the account `ar.rule.5.6` names.
- Commands: plain `git` and `gh`; this machine's other spellings are in `.reverse-ponytail/sources.local.json`.
- Branches: work on `dev`; a push is `git push origin dev:rc`; `main` is the default branch, pushed only as [localrule.4.defaultbranch](#localrule.4.defaultbranch) says.
- Work folder: `work/` - trees in `work/trees/`, agent reports in `work/agent-reports/`, the interim loop in `work/interim/`.
- Full test run, from 3b, in place of `ar.rule.6.1`: `tools/test`, in its own call, judged by its exit code. It runs each tool's tests under a 300-second limit, not 60, as the retention tests build throwaway git repositories.
- Version: none until #4 makes the plugin. From then until v1, in place of `ar.rule.6.2`: `0.1.0-dev.N`, N the repository's commit count with the commit itself (`git rev-list --count HEAD` plus one). A commit that changes what the plugin does writes it into the version files; one that does not, such as a README update, leaves them as they are, so its number is skipped in what users see and no update is offered for it. After v1: decided at the release.
- Owner's review: agent-review.nvim, as `ar.rule.8.6` says, run from this repository with the tool path in `.reverse-ponytail/sources.local.json`. A review still open from the last commit is closed, with any other open review, by `bin/agent-review start --replace` once the owner agrees, in place of `:AgentReview close`.
- Commit size: 200 to 400 lines with tests, as `ar.rule.2.18` says.

## 1. Take the issue

- <a id="localrule.12.issuetextshown"></a>**localrule.12.issuetextshown:** Changes `ar.rule.1.5`, which files an issue asked for mid-task with no text shown first: the issue's text is quoted whole, and posted on the owner's yes, as `ar.rule.6.11` asks of text put to the owner. A word with two meanings is asked in the same message, in place of the reading `ar.rule.1.5` takes.

### Where these come from

- **[localrule.12.issuetextshown](#localrule.12.issuetextshown): the text shown first.** On 2026-11-28 #2 was filed with a body the owner had not seen, partly the agent's own lines, and GitHub keeps every edit. On 2026-11-30 #18 and #19, asked for mid-task, were quoted whole with their readings asked, and posted on the owner's answers.

## 2. Write the plan

- <a id="localrule.5.issuesfirst"></a>**localrule.5.issuesfirst:** A parent plan's sub-issues are all filed first, each with what is known, what it is expected to do and what is open, and no plan; each is then planned in turn, when the owner picks it.
- <a id="localrule.8.keys"></a>**localrule.8.keys:** Plans, issues and comments name rules, decisions and questions by key, as #2's plan defines them ("Keys"), linked where the definition is in the same text.
- <a id="localrule.9.runfirst"></a>**localrule.9.runfirst:** A plan's claim about what a command does on this machine is run once before the plan is posted.

### Where these come from

- **[localrule.5.issuesfirst](#localrule.5.issuesfirst): issues first.** On #1 (2026-11-28), once its plan was posted, one sub-issue was filed and at once planned in detail; the owner stopped that and asked for every issue to be filed first, without plans, and taken one at a time. #3 to #17 were then filed before any plan was written.
- **[localrule.8.keys](#localrule.8.keys): keys.** In #2's planning (2026-11-29) the owner asked for exact names a link can reach, in place of labels such as L1, for every rule and reference, and for the format to reach the documents users write with the plugin. The format is in #2's plan ("Keys") and in a comment on #3.
- **[localrule.9.runfirst](#localrule.9.runfirst): run it first.** #2's plan said `gh` finds the repository from `origin`; 0a's build review ran it and found that `gh.exe` here cannot resolve `origin`'s SSH host alias, which the Repository setting now works around.
- **`ar.rule.2.18`: commit sizes here.** #2's commits, planned at about 130, 300, 430, 400, 340, 440 and 1,200 lines, landed as 67, 399, 661, 964, 463, 550 and 1,633; tests were 218 of 399, 320 of 661, 574 of 964, 242 of 463 and 364 of 550 lines in 0b to 0f. #3's first commits, planned at about 70 (and the ledger lines), 550 to 650, 150, 450 to 600, and 200 core and draft lines (and 92 ledger lines), landed at 70 (and 120 ledger lines), 1,126, 537, 420, and 277 (and 92 ledger lines), in 3a to 3e; 3e's 277 are 253 core and draft lines and 24 of the retention check and its tests.

## 4. The owner's round

- <a id="localrule.6.showedits"></a>**localrule.6.showedits:** Changes `ar.rule.3.3` and adds to `ar.rule.4.3`: after a review, each proposed change is shown with its section and its old and new text, and only those the owner picks are made, each block in place; a plan tab is never re-imported whole, as that resets its tables' column widths and detaches comments.
- <a id="localrule.15.reviewsize"></a>**localrule.15.reviewsize:** Before material is put to the owner to read whole - a report, a doc of every piece - its size is said, in items and lines, and the part that needs a decision is offered on its own.

### Where these come from

- **[localrule.6.showedits](#localrule.6.showedits): show the edits.** In #2's planning (2026-11-29) the plan tab was replaced whole three times (rounds 2, 5 and 6): each time the column widths the owner had set were reset, and in round 5 a comment thread on the replaced text had to be detached; the owner then asked to see what a review needs changed before any change is made, and not to be given a rewritten doc again.
- **[localrule.15.reviewsize](#localrule.15.reviewsize): the size of a reading.** On 2026-11-30 the 0g review doc held both sources whole, about 1,600 pieces. The owner found it too long to read, read the table of 18 uncertain marks, and moved the rest into #3's commits.
- **`ar.rule.4.5`: an approval that grew.** On 2026-12-01, while 3e was being built, the owner approved letting a kept title target `WORKFLOW.md#`. As built, that section also held the opening's paragraphs, which 12 more pieces then targeted, and the ask named only the title. A side agent's note raised it; it was put to the owner as its own question before the commit.

## 5. Post, then build

- <a id="localrule.7.finallinks"></a>**localrule.7.finallinks:** A Final's links point at GitHub anchors: an `<a id>` on each target, linked as `#user-content-<id>` and checked with `gh api markdown` before posting, never the doc's own block ids; a link between the two comments of a split Final is written as code.

### Where these come from

- **[localrule.7.finallinks](#localrule.7.finallinks): links in a Final.** #2's plan held 40 links to the doc's own block ids, which mean nothing on GitHub. Its Final's 20 links were written as `#user-content-` anchors instead, and GitHub's render, which gave headings no ids, matched every one. In a Final it takes the place of the `#<key>` form in #2's "Keys", which is not checked on GitHub yet.

## 6. Prepare the commit

- <a id="localrule.1.retention"></a>**localrule.1.retention:** No piece of the source workflows is lost: the retention ledger accounts for each. From the commit that adds the ledgers, `python3 tools/retention/check.py` runs in its own call before each commit ask, again from the pre-commit hook, on the message from the commit-msg hook, and on each pushed commit from the pre-push hook. The ask lists the pieces the commit converted, held or dropped, and every quote whose kind it changed. The build review reads every piece the commit gave an outcome other than kept, every flagged piece it kept, every piece whose quote kinds it changed, and the check's reading list.
- <a id="localrule.14.commacuts"></a>**localrule.14.commacuts:** A comma cut is marked where a comma separates requirements of a rule, so that one can be dropped while the rest stays: the items of a required list, a second case added with ", or ...,", a trailing ", not ..." that states a requirement of its own, and a qualifier that is a requirement of its own, such as "unpushed commits included". No cut at an introductory phrase, a list of examples, or an apposition that holds no required item; and none that parts a subject from its verb where the piece between them is no requirement of its own. Cuts go through a build review before the commit that writes them, as a cut added later moves keys.
- <a id="localrule.16.closingkeyword"></a>**localrule.16.closingkeyword:** Adds to `ar.rule.6.12`: of an issue's commits, each but the last ends "Refs #N"; the last, which completes the issue, ends "Fixes #N", and GitHub closes the issue when that commit reaches origin's default branch. The commit that completes a parent issue's last sub-issue also ends "Fixes #<parent>". An issue an outside user opened is named "Refs #N" in its last commit too, as `ar.rule.6.12` says, and is closed by hand; an issue that gets no commit, such as a duplicate or one not done, is closed by the owner. Apart from those, no issue is closed by hand. `ar.rule.1.2`'s search of the history covers "Refs #N" as well as "Fixes #N".

### Where these come from

- **[localrule.1.retention](#localrule.1.retention): retention.** Planned on #1 ("Retention: nothing lost") before any rule of the core was written: a rule can lose a clause and still read whole, so every piece of both sources is accounted for in a ledger, and a commit that loses one is refused.
- **[localrule.14.commacuts](#localrule.14.commacuts): where commas are cut.** In 0g (2026-11-30) the first pass cut 438 commas in 231 sentences. The build review found 28 more in 21 sentences, and one cut in both sources that parted a subject from its verb, leaving a piece that is no requirement of its own.
- **[localrule.16.closingkeyword](#localrule.16.closingkeyword): the closing keyword.** On 2026-11-30 the owner set this for every issue's commits. #2's eight commits had each ended "Part of #2", so no commit would ever close #2; before anything was pushed, their messages were rewritten, seven to "Refs #2" and the last, 0g, to "Fixes #2". Until v1's release `main` moves only as [localrule.4.defaultbranch](#localrule.4.defaultbranch) says, so an issue closes when v1 reaches `main`. A parent issue, whose work is all in its sub-issues, and an issue that gets no commit were settled the same day.

## 9. After the last commit

- <a id="localrule.3.releasegate"></a>**localrule.3.releasegate:** v1 is released only when `python3 tools/retention/check.py --release` passes: no piece pending, no quote unmarked, no owner's quote found in any tracked file, and every piece that needs a build review's reading read against its target as that target now stands.
- <a id="localrule.4.defaultbranch"></a>**localrule.4.defaultbranch:** Changes `ar.rule.9.1`, which pushes nothing to `main`: `main` is pushed twice, at the first push, holding the repository's first commit alone and made the default branch, and at v1's release, moved to the release commit. Every other push is `dev` to `rc`, as `ar.rule.9.1` says.
- <a id="localrule.10.learnings"></a>**localrule.10.learnings:** Changes `ar.rule.9.3`: where it names the four counts in `AGENTS.md`, they are agent-review.nvim's at `31d0e70` - Verified, Required, Adding value, Not a duplicate - and each item says how it passed each. agent-review.nvim's `/learnings` skill is not installed here: its steps are followed from `ar.rule.9.3`, with the skill's own check, at `31d0e70` in `.claude/skills/learnings/SKILL.md`, for something learned from another project, proposed for the README's References.
- <a id="localrule.11.noremoval"></a>**localrule.11.noremoval:** Changes `ar.rule.9.3`: nothing recorded is removed. A learnings round may add or correct; an entry another one takes over stays, saying where it moved, and a fact shown wrong is corrected in place, the correction said.

### Where these come from

- **[localrule.3.releasegate](#localrule.3.releasegate): the release gate.** Planned on #1 ("The release gate", `issue1.decision.16`): v1 waits until no piece is pending, every piece not kept word for word and every flagged kept piece has been read by a build review, and no passage of the owner's words is in any file of this repository.
- **[localrule.4.defaultbranch](#localrule.4.defaultbranch): the default branch.** A user installs the plugin from the repository's default branch, and GitHub makes the first branch pushed the default; pushed alone, `rc` would become it, and an install before v1 would get work in progress. Until v1, `main` holds no plugin, so an install fails rather than taking work in progress.
- **[localrule.10.learnings](#localrule.10.learnings): the learnings round.** The first learnings round here (2026-11-29) followed `ar.rule.9.3` without the four counts, which sit in agent-review.nvim's `AGENTS.md`, and without the `/learnings` skill's References check; the owner asked whether the round matched agent-review.nvim's learnings setup, which may be added to here but not cut.
- **[localrule.11.noremoval](#localrule.11.noremoval): nothing removed.** In the same round the owner allowed additions but no removals; a proposal to remove three memory notes that local rules took over was withdrawn, and the notes now point at those rules.

## A. Agents in the loop

- <a id="localrule.13.ownprocesses"></a>**localrule.13.ownprocesses:** Adds to `ar.rule.a.6`: the agent itself, not only its reviewers, stops only processes it started, by process id.

### Where these come from

- **[localrule.13.ownprocesses](#localrule.13.ownprocesses): its own processes.** During 0d (2026-11-30) a `pkill -f` on a pattern stopped the agent's own waiting loop.
- **`ar.rule.a.1`: timings measured here.** On 2026-11-29 and 30: plan reviews of #2's rounds 1 and 6, 13.6 and 10.0 minutes, 191 and 161 k tokens; build reviews of 0a and the learnings commit, 2.2 and 2.7 minutes, 68 and 71 k; of 0b to 0g, 4.5, 5.6, 7.9, 6.4, 12.4 and 7.5 minutes, and 88, 104, 116, 96, 113 and 156 k, on commits that landed at 399, 661, 964, 463, 550 and 1,633 lines. Times and tokens are the agents' own records; the times the reports give for themselves run two to three times higher. On 2026-11-30 and 2026-12-01, #3: plan reviews of its plan, 7.4 and 6.3 minutes, 159 and 144 k tokens; a review of quote marks, 2.4 minutes and 155 k; build reviews of 3a to 3e, 4.9, 6.3, 3.8, 4.0 and 6.2 minutes, and 120, 137, 122, 105 and 138 k, on commits that landed at 190, 1,126, 537, 420 and 369 lines; of the localrule.16 commit, 1.6 minutes and 69 k, on 2 lines.
- **`ar.rule.a.2`: a measurement's cost.** On 2026-11-30 #3's layout B runs were projected at about 0.5 M tokens and cost 724 k: 709,965 for its 12 runs, about 59 k a run, and 14,195 for their scorer (`tools/measure/results.md`). Earlier runs of the same kind had cost 47 k a run in the dry run, against its plan of up to 150 k, and 28 k a run in the rules-only check.
