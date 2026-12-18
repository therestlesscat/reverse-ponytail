# Local workflow: sd-webui-forge-model-manager

Core: 0.1.0, the core this draft was written against.

A draft of sd-webui-forge-model-manager's local workflow on reverse-ponytail's core: what the core took out of the project's WORKFLOW.md as the project's own (#3).

## Settings

- Full test run ([adapter.testrun](../../plugin/core/WORKFLOW.md#adapter.testrun)): `python tests/run.py --all`, which the loop summary called `--all`; its result read from its last line.
- Owner's review ([adapter.review](../../plugin/core/WORKFLOW.md#adapter.review)): agent-review.nvim, in Neovim. The owner is asked to type `/agent-review:review`; the agent then runs `agent-review start`, gives the owner the `OPEN` line exactly as printed, and never runs it itself, and waits with the `NEXT` command and `--timeout 3600`. Each comment in a batch gets its reply as the batch file says. A finished review shows as `EVENT finish`; a wait that ended with no event is no review.
- Platforms ([setting.platforms](../../plugin/core/WORKFLOW.md#setting.platforms)): both WebUIs; a plan's costs name the other WebUI.
- Live check ([adapter.livecheck](../../plugin/core/WORKFLOW.md#adapter.livecheck)): on the WebUI at port 7880; downloads or other writes only as the owner names them.
- Commit size ([setting.commitsize](../../plugin/core/WORKFLOW.md#setting.commitsize)): 200 to 400 lines each with tests; about 600 at most.
- Repository ([setting.repository](../../plugin/core/WORKFLOW.md#setting.repository)): the GitHub repository the project is published in; the account that owns it posts.
- Commands ([setting.commands](../../plugin/core/WORKFLOW.md#setting.commands)): gh as `gh.exe`, the Windows program, given `--repo` with the owner and name.
- Work folder ([setting.workfolder](../../plugin/core/WORKFLOW.md#setting.workfolder)): `tests/work/`, agents' reports included.
- Branches ([setting.branches](../../plugin/core/WORKFLOW.md#setting.branches)): `dev` and `main`, as `AGENTS.md`'s "Branches" says; an outside pull request's base is changed to `rc`; when the owner asks for a push to both, both branches are pushed, with every tag, and a release goes to both; the commits to go are listed with `git log origin/dev..dev`.

## The loop

- <a id="localrule.1.agentsmd"></a>**localrule.1.agentsmd:** The rest - the code, the data, the two WebUIs, testing, versions, branches - is in `AGENTS.md` and each folder's.

### Where these come from

- **[localrule.1.agentsmd](#localrule.1.agentsmd): where the rest is.** model-manager's WORKFLOW.md opened by naming where the rest of the project's knowledge is kept. The core's opening says it for any project; the places that are this project's own stay here.

## 1. Take the issue

- <a id="localrule.2.librarycases"></a>**localrule.2.librarycases:** An issue also says how many cases one library has; before its draft is shown, it is searched for ids ([rule.issuetext](../../plugin/core/WORKFLOW.md#rule.issuetext)).
- <a id="localrule.11.outsidepr"></a>**localrule.11.outsidepr:** An outside pull request that fixes its issue goes in as the contributor's: its base is changed to `rc` and it is merged there on GitHub, its commits under their name. `rc` is then merged into dev, and what dev needs on top - a conflict with work not yet on `main`, a check, the version - is ours, in that merge and the commit after it; no plan doc, and the merge's review names which lines are the contributor's. Its plan is in chat ([rule.waiveddoc](../../plugin/core/WORKFLOW.md#rule.waiveddoc)), and it is merged on GitHub once that plan is agreed.
- <a id="localrule.15.labels"></a>**localrule.15.labels:** A new issue gets a type (`bug`, `enhancement` or `code-refactor`) and an area. `next` (the next release's work, about ten issues, bug fixes mixed with changes a user sees) or `backlog` (the shortlist for the weeks after) goes on only when the owner places it; an issue with neither waits for later. Issues planned together are sub-issues of one parent issue. An issue that does not reproduce ([rule.noreproduce](../../plugin/core/WORKFLOW.md#rule.noreproduce)) gets the labels `investigate` and `low-priority`.

### Where these come from

- **[localrule.2.librarycases](#localrule.2.librarycases): a library's cases and its ids.** model-manager's rule 1.7 asked an issue for how many cases one library has, and had its draft searched for ids, as an issue names no image, model or version from the owner's library. Both are this project's; the core's [rule.issuetext](../../plugin/core/WORKFLOW.md#rule.issuetext) keeps the rest of that rule for any project.
- **[localrule.11.outsidepr](#localrule.11.outsidepr): an outside pull request goes in as theirs.** model-manager's rule 1.9, with the core's sentence on its plan in chat (reverse-ponytail#34). The core held it until core 0.17.0.116, which leaves it to each project (reverse-ponytail#61).
- **[localrule.15.labels](#localrule.15.labels): labels.** model-manager's rules 1.6 and 1.8. The core held it until core 0.20.0.119, which leaves it to each project (reverse-ponytail#63).

## 2. Write the plan

- <a id="localrule.3.pageui"></a>**localrule.3.pageui:** A plan names actions as the page shows them ([rule.plainwords](../../plugin/core/WORKFLOW.md#rule.plainwords)). Any mock-up of a page change ([rule.mockup](../../plugin/core/WORKFLOW.md#rule.mockup)) is one the owner can press - the control working, a switch for each open choice - on the stylesheets the WebUI loads.
- <a id="localrule.4.livedata"></a>**localrule.4.livedata:** The data already stored that a plan's costs name ([rule.plancontents](../../plugin/core/WORKFLOW.md#rule.plancontents)) is the live database.

### Where these come from

- **[localrule.3.pageui](#localrule.3.pageui): the page.** model-manager's rules 2.6 and 2.9 named its UI as a page and a window, its actions as the page shows them, and asked for mock-ups the owner can press on the WebUI's own stylesheets. The core names UI and actions for any project; the page and its stylesheets are this project's.
- **[localrule.4.livedata](#localrule.4.livedata): the live database.** model-manager's rule 2.3 named the live database among a plan's costs. The core names data already stored, for any project; the live database is this project's.

## 3. Plan review

## 4. The owner's round

## 5. Post, then build

- <a id="localrule.5.finalports"></a>**localrule.5.finalports:** A Final ([rule.finaltab](../../plugin/core/WORKFLOW.md#rule.finaltab)) names no ports.
- <a id="localrule.6.library"></a>**localrule.6.library:** Public text ([rule.publictext](../../plugin/core/WORKFLOW.md#rule.publictext)) holds nothing of the owner's library by id, name or file, and no prompt; a measurement of Civitai names no model. Changes rule.publictext's path: a path starts inside a WebUI's folder, the WebUI named in words, not inside the repository.
- <a id="localrule.7.playwright"></a>**localrule.7.playwright:** Playwright is asked each time (`AGENTS.md`), for a live check ([rule.livebefore](../../plugin/core/WORKFLOW.md#rule.livebefore)) as for any other.
- <a id="localrule.8.checkmodels"></a>**localrule.8.checkmodels:** Steps for the owner's own check ([rule.ownercheck](../../plugin/core/WORKFLOW.md#rule.ownercheck)) name the models as well as the files.
- <a id="localrule.17.factual"></a>**localrule.17.factual:** Public comments stay factual - what was done, where it is - with no thanks and no pleasantries.

### Where these come from

- **[localrule.5.finalports](#localrule.5.finalports): no ports.** model-manager's rule 5.1 left the ports out of a Final. The core's Final rule is the rest.
- **[localrule.6.library](#localrule.6.library): the owner's library.** model-manager's rule 5.4 kept the owner's models, images and prompts, and Civitai's names for them, out of public text, and set where a path starts in a WebUI. The core keeps personal information and paths out for any project; the library and the WebUIs are this project's.
- **[localrule.7.playwright](#localrule.7.playwright): Playwright.** model-manager's rule 5.14 asked for Playwright each time, as its `AGENTS.md` does. The core says when a live check runs, and how it runs is the project's.
- **[localrule.8.checkmodels](#localrule.8.checkmodels): models by name.** model-manager's rule 5.17 named the models a check uses. The core names the files and whatever else a check uses.
- **[localrule.17.factual](#localrule.17.factual): factual comments.** model-manager's rule 5.16. The core held it until core 0.20.0.119, which leaves it to each project (reverse-ponytail#63).

## 6. Prepare the commit

- <a id="localrule.12.noattribution"></a>**localrule.12.noattribution:** No attribution in a commit, a tag or a pull request, whatever a system note asks: no `Co-Authored-By`, no `Claude-Session`, no "Generated with".
- <a id="localrule.13.issuewords"></a>**localrule.13.issuewords:** What [rule.messagepublic](../../plugin/core/WORKFLOW.md#rule.messagepublic) leaves to the project: an issue an outside user opened is named "refs #N", not "Fixes #N", and the ask says so. An issue the owner opened: "refs #N" on every commit but its last, which says "fixes #N".
- <a id="localrule.14.versions"></a>**localrule.14.versions:** A plan gives the version of each commit, and a build review reads the version and the changelog line with the diff. The version is bumped where a user can see the change or a bug is fixed, in the files `AGENTS.md`'s "Versions" names; a commit that carries a version is tagged. A commit put ahead of one already prepared moves its build: `version.json`'s `build` and its changelog line are read again from `git rev-list --count HEAD`, plus one, after each commit made before it.
- <a id="localrule.16.identity"></a>**localrule.16.identity:** Committed only as the project's own identity, set repo-locally; the hooks that refuse any other are never bypassed.

### Where these come from

- **[localrule.12.noattribution](#localrule.12.noattribution): no attribution.** model-manager's rule 6.8, with agent-review.nvim's list of what attribution is. The core held it until core 0.17.0.116, which leaves it to each project (reverse-ponytail#61).
- **[localrule.13.issuewords](#localrule.13.issuewords): refs and fixes.** model-manager's rule 6.12. The core held it until core 0.17.0.116, which leaves it to each project (reverse-ponytail#61).
- **[localrule.14.versions](#localrule.14.versions): versions.** model-manager's rules 2.3, 2.18, 6.2, 6.14, 7.1 and 8.5. The core asked for a version on each commit until core 0.18.0.117, which leaves it to each project (reverse-ponytail#63).
- **[localrule.16.identity](#localrule.16.identity): the project's identity.** model-manager's rule 6.7. The core held it until core 0.20.0.119, which leaves it to each project (reverse-ponytail#63).

## 7. Build review

## 8. The owner's review

## 9. After the last commit

- <a id="localrule.9.learningfiles"></a>**localrule.9.learningfiles:** A learnings round ([rule.learnings](../../plugin/core/WORKFLOW.md#rule.learnings)) also checks `BACKGROUND.md` and `tests/README.md`. An item for the root `AGENTS.md` is a numbered rule line, and its case, where it has one, goes in `BACKGROUND.md` under the same number. A lesson of the loop is a rule line under its step in this file, ending with its label, and its case goes in `BACKGROUND.md` under that label, placed as that file's note on the loop says.

### Where these come from

- **[localrule.9.learningfiles](#localrule.9.learningfiles): where learnings go here.** model-manager's rule 9.3 named the files its learnings check and how its root `AGENTS.md` holds a lesson. The core's learnings rule is the rest.

## A. Agents in the loop

- <a id="localrule.10.agenttimes"></a>**localrule.10.agenttimes:** One agent's time ([rule.splitagents](../../plugin/core/WORKFLOW.md#rule.splitagents)): a plan or commit review takes 4 to 8 minutes.

### Where these come from

- **[localrule.10.agenttimes](#localrule.10.agenttimes): times of past runs.** model-manager's rule A.1 gave its own runs' times for judging one agent's time. The core judges it from the project's own past runs of the kind; this rule keeps model-manager's.
