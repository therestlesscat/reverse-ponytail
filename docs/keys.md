# Keys

Every rule, setting and adapter of the core, every local rule, and every decision and question of an issue has a key: an exact name a link can reach. The core's rule [rule.keys](../plugin/core/WORKFLOW.md#rule.keys) asks plans, issues, comments and a project's local workflow to name each of these by its key. This page explains the format.

## The format

A key is lower-case words and numbers joined by dots, the most general part first, its first word saying what it names.

| What | Key | Example |
| --- | --- | --- |
| A core rule | `rule.<name>` | `rule.commitsize` |
| A local rule | `localrule.<number>.<name>` | `localrule.4.defaultbranch` |
| A source's rule, at its pin | `<source>.rule.<step>.<number>` | `ar.rule.9.1` |
| A source's line, at its pin | `<source>.line.<number>` | `mm.line.402` |
| A piece of a source | `<source>.<block>.s<sentence>[.c<clause>]` | `mm.rule.2.3.s1.c4` |
| A setting | `setting.<name>` | `setting.commitsize` |
| An adapter | `adapter.<name>` | `adapter.testrun` |
| A section of the core | `loop.<name>` | `loop.takeissue` |
| A decision of an issue | `issue<number>.decision.<number>` | `issue1.decision.15` |
| A question of an issue's plan | `issue<number>.question.<number>` | `issue2.question.4` |

- `<name>` is lower-case words run together, with no spaces, dots or hyphens. It is given when the thing is written and never changed, as links name it.
- A key is never reused. A removed local rule is deleted, its key with it; a removed rule, setting or adapter of the core keeps its key, its text marked retired.
- A core rule's key holds no step or number, so a rule moved to another step keeps its key.
- A local rule's number is its place in the order the local rules were added.
- The three source forms are this repository's own records: `<source>` is `mm` (model-manager's WORKFLOW.md) or `ar` (agent-review.nvim's), the two workflows the core was combined from. [sources.md](sources.md) names a source's rules by these keys, as `mm.rule.1.1`, and its other parts by their step, as `mm.step.1`. A project's documents need only the other forms.

## Defining a key

A rule opens with an HTML anchor of its key, then the key in bold with a colon:

```markdown
- <a id="rule.commitsize"></a>**rule.commitsize:** The plan lists its commits, ...
```

A heading is not used, as GitHub drops the dots from a heading's anchor; a section of the core, which has a heading, has the anchor of its key on the line above it. A rule's backgrounds link back to it: a background bullet is titled with a link to its rule, or a group of bullets opens with an italic line, `*Backs [rule.x](#rule.x).*`, linking each rule the group backs.

## Naming and linking a key

Text names a rule by its key, never by a number alone, as a number does not say which file it is in. Where a document holds the key's definition, or reaches it in a file of the same repository, the key is a link to it; elsewhere it is written as code.

- In a file of the repository, a link is the file's path relative to the linking file, then `#` and the key: `[rule.commitsize](../plugin/core/WORKFLOW.md#rule.commitsize)`, or `#rule.commitsize` within the same file.
- In an issue or a comment, GitHub gives each anchor the id `user-content-<key>`, and a link is written that way: `[rule.commitsize](#user-content-rule.commitsize)`.

Not yet verified: on GitHub's view of a repository file, a `#<key>` link is expected to reach the anchor all the same. This is confirmed when the core is first pushed.
