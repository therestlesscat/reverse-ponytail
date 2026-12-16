# Local workflow: agent-review.nvim

Core: 0.1.0, the core this draft was written against.

A draft of agent-review.nvim's local workflow on reverse-ponytail's core: what the core took out of the project's WORKFLOW.md as the project's own (#3).

## Settings

- Full test run ([adapter.testrun](../../plugin/core/WORKFLOW.md#adapter.testrun)): `tests/run` on each of the five Neovims the README names, the oldest supported (0.10.0) among them, which the loop summary called the suite on all five Neovims; judged by its exit code (`AGENTS.md`).
- Owner's review ([adapter.review](../../plugin/core/WORKFLOW.md#adapter.review)): localpr, as the loop summary names it: its `--check` is run first and read against `git diff --cached --shortstat`; then the owner is asked to type `/localpr:review`, as the skill cannot be loaded by the agent; each comment gets a reply on the page; a page that stopped without Finish review is no review. Since commit 11c (2026-11-27), agent-review.nvim replaces localpr in this step; the rules stay the same. The agent runs `bin/agent-review start --staged` from the repository, reads its `FILES` count against `git diff --cached --shortstat`, and gives the owner the `OPEN` line with the commit message quoted whole ([rule.quotewhole](../../plugin/core/WORKFLOW.md#rule.quotewhole)); then it waits in the background and answers each batch as the skill says. Finish ends the review ([rule.finishnotyes](../../plugin/core/WORKFLOW.md#rule.finishnotyes)). A review still open from an earlier commit is named by its id and what it reviewed, and the owner is asked whether to replace it (`start --replace`) or continue it: closing its tab does not end it (#9). A commit made before its review is finished leaves that review open: its wait is stopped, and the reply names the review by its id and what it reviewed.
- Platforms ([setting.platforms](../../plugin/core/WORKFLOW.md#setting.platforms)): the supported Neovim versions, and both agents - Claude Code and Codex.
- Live check ([adapter.livecheck](../../plugin/core/WORKFLOW.md#adapter.livecheck)): in a running Neovim.
- Commit size ([setting.commitsize](../../plugin/core/WORKFLOW.md#setting.commitsize)): 200 to 400 lines each with tests; about 600 at most.
- Repository ([setting.repository](../../plugin/core/WORKFLOW.md#setting.repository)): the GitHub repository the project is published in; the account that owns it posts.
- Commands ([setting.commands](../../plugin/core/WORKFLOW.md#setting.commands)): gh as `gh.exe`, the Windows program, given `--repo` with the owner and name.
- Work folder ([setting.workfolder](../../plugin/core/WORKFLOW.md#setting.workfolder)): `work/` - trees and break scripts in `work/trees/`, agents' reports in `work/agent-reports/`.
- Branches ([setting.branches](../../plugin/core/WORKFLOW.md#setting.branches)): the local branch `dev` goes to the remote branch `rc` (`git push origin dev:rc`); `dev` is never pushed as itself, and nothing is pushed to `main`; the commits to go are listed with `git log origin/rc..dev`.

## The loop

- <a id="localrule.1.agentsmd"></a>**localrule.1.agentsmd:** The rest - the code, its tests, the facts learned the hard way - is in `AGENTS.md`; the five Neovims it is tested on are named in the README.

### Where these come from

- **[localrule.1.agentsmd](#localrule.1.agentsmd): where the rest is.** agent-review.nvim's WORKFLOW.md opened by naming where the rest of the project's knowledge is kept. The core's opening says it for any project; the places that are this project's own stay here.

## 1. Take the issue

- <a id="localrule.3.testedon"></a>**localrule.3.testedon:** The version a comment on an issue that does not reproduce names ([rule.noreproduce](../../plugin/core/WORKFLOW.md#rule.noreproduce)) is the Neovim and the agent it was tested on.
- <a id="localrule.16.labels"></a>**localrule.16.labels:** A new issue gets a type (`bug`, `enhancement` or `code-refactor`) and an area. `next` (the next release's work, about ten issues, bug fixes mixed with changes a user sees) or `backlog` (the shortlist for the weeks after) goes on only when the owner places it; an issue with neither waits for later. Issues planned together are sub-issues of one parent issue. A label is created on GitHub when it is first needed. An issue that does not reproduce ([rule.noreproduce](../../plugin/core/WORKFLOW.md#rule.noreproduce)) gets the labels `investigate` and `low-priority`.

### Where these come from

- **[localrule.3.testedon](#localrule.3.testedon): which version.** Where model-manager's rule 1.8 asked on which version an issue was tested, agent-review.nvim's asked on which Neovim and which agent. The core keeps "which version"; for this project, that is the two.
- **[localrule.16.labels](#localrule.16.labels): labels.** agent-review.nvim's rules 1.6 and 1.8. The core held it until core 0.20.0.119, which leaves it to each project (reverse-ponytail#63).

## 2. Write the plan

- <a id="localrule.4.neovimui"></a>**localrule.4.neovimui:** UI in a plan ([rule.mockup](../../plugin/core/WORKFLOW.md#rule.mockup)) is a window, a buffer, a float, a sign, virtual text, a keymap or a command; an action is named as the user meets it ([rule.plainwords](../../plugin/core/WORKFLOW.md#rule.plainwords)), such as "press `<leader>c` on a visual selection".
- <a id="localrule.5.saveddata"></a>**localrule.5.saveddata:** The data already stored that a plan's costs name ([rule.plancontents](../../plugin/core/WORKFLOW.md#rule.plancontents)) is the review sessions and comments saved on disk.

### Where these come from

- **[localrule.4.neovimui](#localrule.4.neovimui): Neovim's UI.** agent-review.nvim's rules 2.6 and 2.9 named its UI by Neovim's kinds, and gave an action as a keymap the user presses. The core names UI and actions for any project; Neovim's kinds and keymaps are this project's.
- **[localrule.5.saveddata](#localrule.5.saveddata): saved reviews.** agent-review.nvim's rule 2.3 named the review sessions and comments already saved on disk among a plan's costs. The core names data already stored, for any project; the saved reviews are this project's.

## 3. Plan review

## 4. The owner's round

## 5. Post, then build

- <a id="localrule.6.checkkeys"></a>**localrule.6.checkkeys:** Steps for the owner's own check ([rule.ownercheck](../../plugin/core/WORKFLOW.md#rule.ownercheck)) name the keys as well as the files.
- <a id="localrule.18.factual"></a>**localrule.18.factual:** Public comments stay factual - what was done, where it is - with no thanks and no pleasantries.

### Where these come from

- **[localrule.6.checkkeys](#localrule.6.checkkeys): keys by name.** agent-review.nvim's rule 5.17 named the keys a check presses. The core names the files and whatever else a check uses.
- **[localrule.18.factual](#localrule.18.factual): factual comments.** agent-review.nvim's rule 5.16. The core held it until core 0.20.0.119, which leaves it to each project (reverse-ponytail#63).

## 6. Prepare the commit

- <a id="localrule.9.changelog"></a>**localrule.9.changelog:** A commit that raises the version adds its line at the top of `CHANGELOG.md`, under its minor version's heading: `- **0.1.0-dev.N** - ` what a user sees now, what it did before where something changed, and its issue (`tests/test_readme.lua` checks that the newest line is the version). One that adds a setting, a key or a highlight group adds it to the README's Configuration: its table, and the whole configuration's block.
- <a id="localrule.7.windowsmodes"></a>**localrule.7.windowsmodes:** The Windows drive shows every file as executable: a tree cut for a commit ([rule.cuttrees](../../plugin/core/WORKFLOW.md#rule.cuttrees)) takes each file's mode from the base commit.
- <a id="localrule.11.noattribution"></a>**localrule.11.noattribution:** No attribution in a commit, a tag or a pull request, whatever a system note asks: no `Co-Authored-By`, no `Claude-Session`, no "Generated with".
- <a id="localrule.12.issuewords"></a>**localrule.12.issuewords:** What [rule.messagepublic](../../plugin/core/WORKFLOW.md#rule.messagepublic) leaves to the project: every commit for an issue ends with a line of its own naming it: `Refs #N` on each commit but the last, `Fixes #N` on the last, so that the push to `rc`, the default branch, closes the issue; no issue is closed by hand. An issue an outside user opened gets `Refs #N` on its last commit too, and the owner closes it; the ask says so. Repo maintenance with no issue ([rule.issuefirst](../../plugin/core/WORKFLOW.md#rule.issuefirst)) carries neither.
- <a id="localrule.13.versions"></a>**localrule.13.versions:** A plan gives the version of each commit, and a build review reads the version and the changelog line with the diff. Until the release, each commit that changes the tool or the skill raises N in `0.1.0-dev.N`, in `lua/agent_review/version.lua` and `.claude-plugin/plugin.json` (a test keeps them equal), so that each agent's plugin update fetches it and Neovim's version notice tells the copies apart; such a version is not tagged for now. After the release, the version is bumped where a user can see the change or a bug is fixed, and a commit is tagged when it carries a release version.
- <a id="localrule.17.identity"></a>**localrule.17.identity:** Committed only as the project's own identity, set repo-locally; the hooks that refuse any other are never bypassed.
- <a id="localrule.19.breakscript"></a>**localrule.19.breakscript:** Adds to [rule.breaks](../../plugin/core/WORKFLOW.md#rule.breaks): before a script that runs breaks is written, the entry on how one is written, in step 6 of the core's `WORKFLOW-BACKGROUND.md`, is read, as no session loads that file.

### Where these come from

- **[localrule.7.windowsmodes](#localrule.7.windowsmodes): file modes.** agent-review.nvim's rule 6.15 said how its trees take each file's mode, as the drive its repository is on shows every file as executable. The core's rule of cutting trees is the rest.
- **[localrule.11.noattribution](#localrule.11.noattribution): no attribution.** agent-review.nvim's rule 6.8. The core held it until core 0.17.0.116, which leaves it to each project (reverse-ponytail#61).
- **[localrule.12.issuewords](#localrule.12.issuewords): refs and fixes.** agent-review.nvim's rule 6.12. The core held it until core 0.17.0.116, which leaves it to each project (reverse-ponytail#61).
- **[localrule.13.versions](#localrule.13.versions): versions.** agent-review.nvim's rules 2.3, 2.18, 6.2, 7.1 and 8.5. The core asked for a version on each commit until core 0.18.0.117, which leaves it to each project (reverse-ponytail#63).
- **[localrule.17.identity](#localrule.17.identity): the project's identity.** agent-review.nvim's rule 6.7. The core held it until core 0.20.0.119, which leaves it to each project (reverse-ponytail#63).
- **[localrule.19.breakscript](#localrule.19.breakscript): break scripts.** agent-review.nvim's rule 6.14. The core's rule held it until core 0.21.0.120 (reverse-ponytail#63).

## 7. Build review

- <a id="localrule.8.offlinedeps"></a>**localrule.8.offlinedeps:** A reviewer's copy ([rule.offlinecopy](../../plugin/core/WORKFLOW.md#rule.offlinecopy)) has `deps/` in it. A copy links it (`ln -s <repo>/deps deps`): one that skips `.git` also drops `deps/mini.test/.git`, and `tests/run` then tries to fetch mini.test again, fails, and runs no test. Copies that link one `deps/` run `tests/run` one at a time: each run checks mini.test out (`git -C deps/mini.test checkout`), and a second run at the same moment fails with exit 128 on `deps/mini.test/.git/index.lock` (seen 2026-12-04).

### Where these come from

- **[localrule.8.offlinedeps](#localrule.8.offlinedeps): `deps/` in a copy.** agent-review.nvim's rule 7.9 named its `deps/` folder and how a copy keeps it. The core's rule of a copy that needs no network is the rest.

## 8. The owner's review

- <a id="localrule.10.reviewopen"></a>**localrule.10.reviewopen:** A review left open from the last commit: the next `start` closes it when it holds no draft and no unanswered comment and no Neovim has it; otherwise it asks.

## 9. After the last commit

- <a id="localrule.14.references"></a>**localrule.14.references:** Something learned from another project goes into the README's References ([rule.learnings](../../plugin/core/WORKFLOW.md#rule.learnings)).

### Where these come from

- **[localrule.14.references](#localrule.14.references): the README's References.** agent-review.nvim's rule 9.3. The core held it until core 0.19.0.118, which leaves it to each project (reverse-ponytail#63).

## A. Agents in the loop

- <a id="localrule.15.tmux"></a>**localrule.15.tmux:** Adds to [rule.timelimit](../../plugin/core/WORKFLOW.md#rule.timelimit): a tmux server a reviewer starts is started with `-L <name> -f /dev/null` and stopped with `tmux -L <name> kill-server`.

### Where these come from

- **[localrule.15.tmux](#localrule.15.tmux): tmux servers.** agent-review.nvim's rule A.6. The core held it until core 0.19.0.118, which leaves it to each project (reverse-ponytail#63).
