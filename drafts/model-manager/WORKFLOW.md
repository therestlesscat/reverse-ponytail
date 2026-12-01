# Local workflow: sd-webui-forge-model-manager

A draft of sd-webui-forge-model-manager's local workflow on reverse-ponytail's core: what the core took out of the project's WORKFLOW.md as the project's own (#3).

## Settings

- Full test run ([adapter.testrun](../../WORKFLOW.md#adapter.testrun)): `python tests/run.py --all`, which the loop summary called `--all`.
- Owner's review ([adapter.review](../../WORKFLOW.md#adapter.review)): agent-review.nvim; the owner types `/agent-review:review`.
- Labels ([setting.labels](../../WORKFLOW.md#setting.labels)): the types `bug`, `enhancement` and `code-refactor`, and an area; `next` for the next release's work and `backlog` for the shortlist for the weeks after; `investigate` and `low-priority` for an issue that does not reproduce.
- Platforms ([setting.platforms](../../WORKFLOW.md#setting.platforms)): both WebUIs; a plan's costs name the other WebUI.
- Live check ([adapter.livecheck](../../WORKFLOW.md#adapter.livecheck)): on the WebUI at port 7880; downloads or other writes only as the owner names them.
- Commit size ([setting.commitsize](../../WORKFLOW.md#setting.commitsize)): 200 to 400 lines each with tests; about 600 at most.

## The loop

- <a id="localrule.1.agentsmd"></a>**localrule.1.agentsmd:** The rest - the code, the data, the two WebUIs, testing, versions, branches - is in `AGENTS.md` and each folder's.

### Where these come from

- **[localrule.1.agentsmd](#localrule.1.agentsmd): where the rest is.** model-manager's WORKFLOW.md opened by naming where the rest of the project's knowledge is kept. The core's opening says it for any project; the places that are this project's own stay here.

## 1. Take the issue

- <a id="localrule.2.librarycases"></a>**localrule.2.librarycases:** An issue also says how many cases one library has; before its draft is shown, it is searched for ids ([rule.issuetext](../../WORKFLOW.md#rule.issuetext)).

### Where these come from

- **[localrule.2.librarycases](#localrule.2.librarycases): a library's cases and its ids.** model-manager's rule 1.7 asked an issue for how many cases one library has, and had its draft searched for ids, as an issue names no image, model or version from the owner's library. Both are this project's; the core's [rule.issuetext](../../WORKFLOW.md#rule.issuetext) keeps the rest of that rule for any project.

## 2. Write the plan

- <a id="localrule.3.pageui"></a>**localrule.3.pageui:** A plan names actions as the page shows them ([rule.plainwords](../../WORKFLOW.md#rule.plainwords)). Any mock-up of a page change ([rule.mockup](../../WORKFLOW.md#rule.mockup)) is one the owner can press - the control working, a switch for each open choice - on the stylesheets the WebUI loads.
- <a id="localrule.4.livedata"></a>**localrule.4.livedata:** The data already stored that a plan's costs name ([rule.plancontents](../../WORKFLOW.md#rule.plancontents)) is the live database.

### Where these come from

- **[localrule.3.pageui](#localrule.3.pageui): the page.** model-manager's rules 2.6 and 2.9 named its UI as a page and a window, its actions as the page shows them, and asked for mock-ups the owner can press on the WebUI's own stylesheets. The core names UI and actions for any project; the page and its stylesheets are this project's.
- **[localrule.4.livedata](#localrule.4.livedata): the live database.** model-manager's rule 2.3 named the live database among a plan's costs. The core names data already stored, for any project; the live database is this project's.

## 3. Plan review

## 4. The owner's round

## 5. Post, then build

## 6. Prepare the commit

## 7. Build review

## 8. The owner's review

## 9. After the last commit

## A. Agents in the loop
