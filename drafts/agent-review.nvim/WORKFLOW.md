# Local workflow: agent-review.nvim

A draft of agent-review.nvim's local workflow on reverse-ponytail's core: what the core took out of the project's WORKFLOW.md as the project's own (#3).

## Settings

- Full test run ([adapter.testrun](../../WORKFLOW.md#adapter.testrun)): `tests/run` on each of the five Neovims the README names, which the loop summary called the suite on all five Neovims.
- Owner's review ([adapter.review](../../WORKFLOW.md#adapter.review)): localpr, the owner typing `/localpr:review`, as the loop summary names it; agent-review.nvim since its commit 11c, as its step 8 says.
- Labels ([setting.labels](../../WORKFLOW.md#setting.labels)): the types `bug`, `enhancement` and `code-refactor`, and an area; `next` for the next release's work and `backlog` for the shortlist for the weeks after; `investigate` and `low-priority` for an issue that does not reproduce.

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

## 3. Plan review

## 4. The owner's round

## 5. Post, then build

## 6. Prepare the commit

## 7. Build review

## 8. The owner's review

## 9. After the last commit

## A. Agents in the loop
