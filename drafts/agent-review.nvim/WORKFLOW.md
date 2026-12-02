# Local workflow: agent-review.nvim

A draft of agent-review.nvim's local workflow on reverse-ponytail's core: what the core took out of the project's WORKFLOW.md as the project's own (#3).

## Settings

- Full test run ([adapter.testrun](../../WORKFLOW.md#adapter.testrun)): `tests/run` on each of the five Neovims the README names, the oldest supported (0.10.0) among them, which the loop summary called the suite on all five Neovims; judged by its exit code (`AGENTS.md`).
- Owner's review ([adapter.review](../../WORKFLOW.md#adapter.review)): localpr, the owner typing `/localpr:review`, as the loop summary names it; agent-review.nvim since its commit 11c, as its step 8 says.
- Labels ([setting.labels](../../WORKFLOW.md#setting.labels)): the types `bug`, `enhancement` and `code-refactor`, and an area; `next` for the next release's work and `backlog` for the shortlist for the weeks after; `investigate` and `low-priority` for an issue that does not reproduce.
- Platforms ([setting.platforms](../../WORKFLOW.md#setting.platforms)): the supported Neovim versions, and both agents - Claude Code and Codex.
- Live check ([adapter.livecheck](../../WORKFLOW.md#adapter.livecheck)): in a running Neovim.
- Commit size ([setting.commitsize](../../WORKFLOW.md#setting.commitsize)): 200 to 400 lines each with tests; about 600 at most.
- Repository ([setting.repository](../../WORKFLOW.md#setting.repository)): the GitHub repository the project is published in; the account that owns it posts.
- Commands ([setting.commands](../../WORKFLOW.md#setting.commands)): gh as `gh.exe`, the Windows program, given `--repo` with the owner and name.
- Versioning ([setting.versioning](../../WORKFLOW.md#setting.versioning)): until the release, each commit that changes the tool or the skill raises N in `0.1.0-dev.N`, in `lua/agent_review/version.lua` and `.claude-plugin/plugin.json` (a test keeps them equal), so that each agent's plugin update fetches it and Neovim's version notice tells the copies apart; such a version is not tagged for now ([rule.commitonyes](../../WORKFLOW.md#rule.commitonyes)). After the release, the version is bumped where a user can see the change or a bug is fixed.
- Work folder ([setting.workfolder](../../WORKFLOW.md#setting.workfolder)): `work/trees/`.

## The loop

- <a id="localrule.1.agentsmd"></a>**localrule.1.agentsmd:** The rest - the code, its tests, the facts learned the hard way - is in `AGENTS.md`; the five Neovims it is tested on are named in the README.

### Where these come from

- **[localrule.1.agentsmd](#localrule.1.agentsmd): where the rest is.** agent-review.nvim's WORKFLOW.md opened by naming where the rest of the project's knowledge is kept. The core's opening says it for any project; the places that are this project's own stay here.

## 1. Take the issue

- <a id="localrule.2.v1plan"></a>**localrule.2.v1plan:** The v1 build's commits are planned on issue #1.
- <a id="localrule.3.testedon"></a>**localrule.3.testedon:** The version a comment on an issue that does not reproduce names ([rule.noreproduce](../../WORKFLOW.md#rule.noreproduce)) is the Neovim and the agent it was tested on.

### Where these come from

- **[localrule.2.v1plan](#localrule.2.v1plan): where v1 is planned.** agent-review.nvim's rule 1.1 named the issue its v1 build's commits are planned on, a fact of this project alone.
- **[localrule.3.testedon](#localrule.3.testedon): which version.** Where model-manager's rule 1.8 asked on which version an issue was tested, agent-review.nvim's asked on which Neovim and which agent. The core keeps "which version"; for this project, that is the two.

## 2. Write the plan

- <a id="localrule.4.neovimui"></a>**localrule.4.neovimui:** UI in a plan ([rule.mockup](../../WORKFLOW.md#rule.mockup)) is a window, a buffer, a float, a sign, virtual text, a keymap or a command; an action is named as the user meets it ([rule.plainwords](../../WORKFLOW.md#rule.plainwords)), such as "press `<leader>c` on a visual selection".
- <a id="localrule.5.saveddata"></a>**localrule.5.saveddata:** The data already stored that a plan's costs name ([rule.plancontents](../../WORKFLOW.md#rule.plancontents)) is the review sessions and comments saved on disk.

### Where these come from

- **[localrule.4.neovimui](#localrule.4.neovimui): Neovim's UI.** agent-review.nvim's rules 2.6 and 2.9 named its UI by Neovim's kinds, and gave an action as a keymap the user presses. The core names UI and actions for any project; Neovim's kinds and keymaps are this project's.
- **[localrule.5.saveddata](#localrule.5.saveddata): saved reviews.** agent-review.nvim's rule 2.3 named the review sessions and comments already saved on disk among a plan's costs. The core names data already stored, for any project; the saved reviews are this project's.

## 3. Plan review

## 4. The owner's round

## 5. Post, then build

- <a id="localrule.6.checkkeys"></a>**localrule.6.checkkeys:** Steps for the owner's own check ([rule.ownercheck](../../WORKFLOW.md#rule.ownercheck)) name the keys as well as the files.

### Where these come from

- **[localrule.6.checkkeys](#localrule.6.checkkeys): keys by name.** agent-review.nvim's rule 5.17 named the keys a check presses. The core names the files and whatever else a check uses.

## 6. Prepare the commit

- <a id="localrule.7.windowsmodes"></a>**localrule.7.windowsmodes:** The Windows drive shows every file as executable: a tree cut for a commit ([rule.cuttrees](../../WORKFLOW.md#rule.cuttrees)) takes each file's mode from the base commit.

### Where these come from

- **[localrule.7.windowsmodes](#localrule.7.windowsmodes): file modes.** agent-review.nvim's rule 6.15 said how its trees take each file's mode, as the drive its repository is on shows every file as executable. The core's rule of cutting trees is the rest.

## 7. Build review

## 8. The owner's review

## 9. After the last commit

## A. Agents in the loop
