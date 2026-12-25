"""3d: the key check (#3's plan, "The key check"): each failure from a small file, and a set that passes."""

import contextlib
import io
import os
import subprocess
import tempfile
import unittest

import check
import split

CORE = """# The loop

- <a id="rule.drybench"></a>**rule.drybench:** The lid is opened on a dry bench. See [rule.gauge](#rule.gauge).
- <a id="rule.gauge"></a>**rule.gauge:** The gauge is read twice, as `rule.drybench` says.

## Settings and adapters

- <a id="setting.benchmat"></a>**setting.benchmat:** The mat under the bench.

```markdown
- <a id="rule.example"></a>**rule.other:** An example in a fence is not read; nor is `rule.nowhere`.
```
"""

LOCAL = """# Local workflow

- <a id="localrule.1.mat"></a>**localrule.1.mat:** Changes [rule.drybench](../WORKFLOW.md#rule.drybench): a felt mat.
- <a id="localrule.2.card"></a>**localrule.2.card:** As [localrule.1.mat](#localrule.1.mat), and `setting.benchmat`. Not checked: `ar.rule.6.11`, `issue1.decision.15`.
"""

GOOD = {"WORKFLOW.md": CORE, ".reverse-ponytail/WORKFLOW.md": LOCAL}


def found(texts, before=None):
    return [what for _, _, what in check.failures(texts, before or {})]


class Failures(unittest.TestCase):
    def test_a_correct_set_passes(self):
        self.assertEqual(check.failures(GOOD, check.keys_in(None)), [])

    def broken(self, path, old, new):
        texts = dict(GOOD)
        self.assertIn(old, texts[path])
        texts[path] = texts[path].replace(old, new)
        return check.failures(texts, {})

    def test_1_an_anchor_and_its_bold_key_differ(self):
        got = self.broken("WORKFLOW.md", '"rule.gauge"></a>**rule.gauge:**', '"rule.gauge"></a>**rule.gage:**')
        self.assertIn(("WORKFLOW.md", 4, "anchor rule.gauge and bold key rule.gage differ"), got)

    def test_1_an_anchor_without_its_bold_key_or_outside_a_bullet(self):
        got = [w for _, _, w in self.broken("WORKFLOW.md", '"rule.gauge"></a>**rule.gauge:**', '"rule.gauge"></a>The gauge')]
        self.assertIn("anchor rule.gauge and bold key (none) differ", got)
        for line in ('  - <a id="rule.deep"></a>**rule.deep:** Indented.\n', 'See <a id="rule.mid"></a>**rule.mid:** here.\n',
                     '## <a id="rule.head"></a>A heading\n'):
            with self.subTest(line=line):
                key = line.split('"')[1]
                self.assertIn(f"anchor {key} does not open a bullet: a definition is `- <a id=...>`",
                              found(dict(GOOD, **{"WORKFLOW.md": CORE + line})))
        quoted = 'An example: `- <a id="rule.x"></a>**rule.y:**` and `[x](#rule.nope)`.\n'
        self.assertEqual(found(dict(GOOD, **{"WORKFLOW.md": CORE + quoted})), [])

    def test_2_a_key_defined_twice(self):
        texts = dict(GOOD, **{"docs/keys.md": '- <a id="rule.gauge"></a>**rule.gauge:** Again.\n'})
        self.assertIn("rule.gauge also defined in WORKFLOW.md line 4", found(texts))
        twice = LOCAL + '- <a id="localrule.1.mat"></a>**localrule.1.mat:** Again.\n'
        self.assertIn("localrule.1.mat defined twice in this file (line 3)",
                      found(dict(GOOD, **{".reverse-ponytail/WORKFLOW.md": twice})))
        other = '- <a id="localrule.1.mat"></a>**localrule.1.mat:** A draft of its own.\n'
        self.assertEqual(found(dict(GOOD, **{"drafts/project/WORKFLOW.md": other})), [])

    def test_3_a_reference_that_reaches_nothing(self):
        cases = [
            ("WORKFLOW.md", "(#rule.gauge)", "(#rule.gaug)", "rule.gaug is not defined in this file"),
            (".reverse-ponytail/WORKFLOW.md", "(../WORKFLOW.md#rule.drybench)", "(WORKFLOW.md#rule.drybench)",
             "rule.drybench is not defined in WORKFLOW.md"),
            (".reverse-ponytail/WORKFLOW.md", "`setting.benchmat`", "`setting.benchmats`",
             "setting.benchmats is not defined in anywhere"),
            ("WORKFLOW.md", "(#rule.gauge)", "(.reverse-ponytail/WORKFLOW.md#rule.gauge)",
             "rule.gauge is not defined in .reverse-ponytail/WORKFLOW.md"),
        ]
        cases.append((".reverse-ponytail/WORKFLOW.md", "(#localrule.1.mat)", "(#rule.gauge)",
                      "rule.gauge is not defined in this file"))
        for path, old, new, words in cases:
            with self.subTest(new=new):
                self.assertIn(words, [w for _, _, w in self.broken(path, old, new)])

    def test_3_links_and_code_spans_in_their_forms(self):
        def refs(line):
            return [(r.key, r.target) for r in check.references("WORKFLOW.md", line)]
        self.assertEqual(refs('[x](#rule.nope "a title") [y](<#rule.gauge>) ``rule.twice``'),
                         [("rule.nope", ""), ("rule.gauge", ""), ("rule.twice", None)])
        self.assertEqual(refs("[x](https://example.invalid/WORKFLOW.md#rule.gauge) `rule.<name>`, `setting.`, `adapter.`"), [])
        self.assertEqual(refs("A link in code: `[x](#rule.nope)`."), [])

    def test_4_a_key_defined_before_is_gone(self):
        before = check.keys_in(None)
        before.update({d.key: d for d in check.definitions("WORKFLOW.md", CORE + '- <a id="rule.old"></a>**rule.old:** Gone.\n')})
        self.assertIn("rule.old, defined before, is no longer defined: retire it in place", found(GOOD, before))
        self.assertNotIn("rule.gauge, defined before, is no longer defined: retire it in place", found(GOOD, before))

    def test_4_a_core_setting_or_adapter_gone_still_fails(self):
        # #39: only a local rule may be deleted; a setting or adapter of the core is retired in place.
        gone = '- <a id="setting.old"></a>**setting.old:** Gone.\n- <a id="adapter.old"></a>**adapter.old:** Gone.\n'
        before = check.keys_in(None)
        before.update({d.key: d for d in check.definitions("WORKFLOW.md", CORE + gone)})
        for key in ("setting.old", "adapter.old"):
            self.assertIn(f"{key}, defined before, is no longer defined: retire it in place", found(GOOD, before))

    def test_4_a_local_rule_deleted_from_one_file_while_another_file_holds_its_key_passes(self):
        # #39: a local rule may be deleted, its key with it; a core key that goes still fails (above).
        draft = '- <a id="localrule.1.mat"></a>**localrule.1.mat:** A draft of its own.\n'
        both = dict(GOOD, **{"drafts/project/WORKFLOW.md": draft})
        before = {check.identity(d): d for p, t in both.items() for d in check.definitions(p, t)}
        self.assertNotIn("localrule.1.mat, defined before, is no longer defined: retire it in place",
                         found(dict(GOOD, **{"drafts/project/WORKFLOW.md": "# A draft\n"}), before))

    def test_5_a_key_of_the_wrong_form(self):
        for bad in ("rule.Gauge", "rule.read-gauge", "rule.gauge.twice", "localrule.x.mat", "setting.bench_mat"):
            with self.subTest(bad=bad):
                got = self.broken("WORKFLOW.md", '"rule.gauge"></a>**rule.gauge:**', f'"{bad}"></a>**{bad}:**')
                self.assertIn(f"{bad}: not lower-case parts joined by dots, its name one word", [w for _, _, w in got])

    def test_6_a_local_rule_number_used_twice(self):
        got = self.broken(".reverse-ponytail/WORKFLOW.md", "localrule.2.card", "localrule.1.card")
        self.assertIn("local rule number 1 used twice: localrule.1.mat and localrule.1.card", [w for _, _, w in got])

    def test_a_fence_closes_only_on_its_own_kind_and_may_be_indented(self):
        text = ("```\nA fence.\n```python\n- <a id=\"rule.inside\"></a>**rule.inside:** Still fenced.\n```\n"
                "  ~~~\n  `rule.nowhere`\n  ~~~\n- <a id=\"rule.after\"></a>**rule.after:** Read.\n")
        self.assertEqual([d.key for d in check.definitions("WORKFLOW.md", text)], ["rule.after"])
        self.assertEqual(check.references("WORKFLOW.md", text), [])

    def test_a_fence_closes_on_a_longer_fence_not_a_shorter_one(self):
        text = ("```\n`rule.nowhere`\n````\n- <a id=\"rule.after\"></a>**rule.after:** Read.\n"
                "````\n`rule.nowhere`\n```\n- <a id=\"rule.inside\"></a>**rule.inside:** Still fenced.\n````\n")
        self.assertEqual([d.key for d in check.definitions("WORKFLOW.md", text)], ["rule.after"])
        self.assertEqual(check.references("WORKFLOW.md", text), [])

    def test_fenced_code_and_other_keys_are_not_read(self):
        self.assertEqual([d.key for d in check.definitions("WORKFLOW.md", CORE)],
                         ["rule.drybench", "rule.gauge", "setting.benchmat"])
        self.assertEqual({r.key for r in check.references(".reverse-ponytail/WORKFLOW.md", LOCAL)},
                         {"rule.drybench", "localrule.1.mat", "setting.benchmat"})


GIT = ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "core.hooksPath=/dev/null"]


BG_CORE = """# The loop

## 1. Start

- <a id="rule.drybench"></a>**rule.drybench:** The lid is opened on a dry bench. Background: [step 1](WORKFLOW-BACKGROUND.md#background.start).
- <a id="rule.gauge"></a>**rule.gauge:** The gauge is read. Background: [step 1](WORKFLOW-BACKGROUND.md#background.start), [step 2](WORKFLOW-BACKGROUND.md#background.measure).
- <a id="rule.lonely"></a>**rule.lonely:** Nothing backs it.

## 2. Measure

- <a id="rule.card"></a>**rule.card:** The card is signed. Background: [step 2](WORKFLOW-BACKGROUND.md#background.measure).
"""

BG = """# Backgrounds

Where the bullets came from.

<a id="background.start"></a>

## 1. Start

### Where these come from

*Backs [rule.drybench](WORKFLOW.md#rule.drybench), [rule.gauge](WORKFLOW.md#rule.gauge).*

- **A drop.** The bench was wet.

<a id="background.measure"></a>

## 2. Measure

### Where these come from

- **[rule.card](WORKFLOW.md#rule.card): unsigned cards.** One was lost.
- **[rule.gauge](WORKFLOW.md#rule.gauge), read once.** It drifted. Not a key: [rule.lonely](#rule.lonely) in the text.
"""


class Backgrounds(unittest.TestCase):
    """#27: the backgrounds file's anchors, and each rule's pointer to the sections that back it."""

    def check(self, core=BG_CORE, bg=BG):
        texts = {"WORKFLOW.md": core, "WORKFLOW-BACKGROUND.md": bg}
        return [w for _, _, w in check.failures(texts, {}) + check.pointer_failures(texts)]

    def test_a_correct_pair_passes(self):
        self.assertEqual(self.check(BG_CORE, BG.replace(" Not a key: [rule.lonely](#rule.lonely) in the text.", "")), [])

    def test_which_sections_back_a_rule(self):
        self.assertEqual(check.backed(BG), {"rule.drybench": ["background.start"],
                                            "rule.gauge": ["background.start", "background.measure"],
                                            "rule.card": ["background.measure"]})

    def test_a_link_in_a_bullets_text_is_no_backing(self):
        # rule.lonely is linked in a bullet's text, not its bold title; that link alone fails as a reference.
        self.assertEqual(self.check(), ["rule.lonely is not defined in this file"])

    def test_a_pointer_missing_wrong_or_where_nothing_backs(self):
        for name, old, new, want in (
                ("missing", " Background: [step 2](WORKFLOW-BACKGROUND.md#background.measure).", "",
                 "rule.card has no pointer to its backgrounds: end it with Background: background.measure"),
                ("one step short", ", [step 2](WORKFLOW-BACKGROUND.md#background.measure).", ".",
                 "rule.gauge points at background.start, but its backgrounds are in background.start, background.measure"),
                ("the wrong step", "dry bench. Background: [step 1](WORKFLOW-BACKGROUND.md#background.start)",
                 "dry bench. Background: [step 2](WORKFLOW-BACKGROUND.md#background.measure)",
                 "rule.drybench points at background.measure, but its backgrounds are in background.start"),
                ("where nothing backs", "Nothing backs it.",
                 "Nothing backs it. Background: [step 1](WORKFLOW-BACKGROUND.md#background.start).",
                 "rule.lonely has no background in WORKFLOW-BACKGROUND.md, so no pointer")):
            with self.subTest(name):
                self.assertIn(old, BG_CORE)
                self.assertIn(want, self.check(BG_CORE.replace(old, new)))

    def test_a_pointer_names_its_steps_in_their_order(self):
        reversed_ = BG_CORE.replace(
            "Background: [step 1](WORKFLOW-BACKGROUND.md#background.start), [step 2](WORKFLOW-BACKGROUND.md#background.measure).",
            "Background: [step 2](WORKFLOW-BACKGROUND.md#background.measure), [step 1](WORKFLOW-BACKGROUND.md#background.start).")
        self.assertNotEqual(reversed_, BG_CORE)
        self.assertIn("rule.gauge points at background.measure, background.start, but its backgrounds are in "
                      "background.start, background.measure", self.check(reversed_))

    def test_a_local_anchor_gone_while_the_cores_of_that_name_stays(self):
        # Each backgrounds file's anchors are its own: one taken away is named, though the other file keeps its name.
        local_bg = '# Local backgrounds\n\n<a id="background.start"></a>\n\n## 1. Start\n'
        before_texts = {"WORKFLOW.md": BG_CORE, "WORKFLOW-BACKGROUND.md": BG, ".reverse-ponytail/WORKFLOW-BACKGROUND.md": local_bg}
        before = {check.identity(d): d for path, text in before_texts.items() for d in check.definitions(path, text)}
        after = dict(before_texts, **{".reverse-ponytail/WORKFLOW-BACKGROUND.md": "# Local backgrounds\n\n## 1. Start\n"})
        self.assertIn((".reverse-ponytail/WORKFLOW-BACKGROUND.md", 3,
                       "background.start, defined before, is no longer defined: retire it in place"),
                      check.failures(after, before))

    def test_a_pointers_label_names_its_sections_step(self):
        wrong = BG_CORE.replace("dry bench. Background: [step 1](WORKFLOW-BACKGROUND.md#background.start)",
                                "dry bench. Background: [step 3](WORKFLOW-BACKGROUND.md#background.start)")
        self.assertNotEqual(wrong, BG_CORE)
        self.assertIn("rule.drybench's pointer calls background.start [step 3], but that section is [step 1]", self.check(wrong))

    def test_a_local_rules_pointer_is_checked_against_the_local_backgrounds(self):
        local = ('# Local\n\n- <a id="localrule.1.mat"></a>**localrule.1.mat:** A mat. '
                 'Background: [the loop](WORKFLOW-BACKGROUND.md#background.loop).\n'
                 '- <a id="localrule.2.card"></a>**localrule.2.card:** A card.\n')
        local_bg = ('# Local backgrounds\n\n<a id="background.loop"></a>\n\n## The loop\n\n'
                    '- **[localrule.1.mat](WORKFLOW.md#localrule.1.mat): a mat.** A case.\n'
                    '- **[localrule.2.card](WORKFLOW.md#localrule.2.card): a card.** Another.\n')
        texts = {".reverse-ponytail/WORKFLOW.md": local, ".reverse-ponytail/WORKFLOW-BACKGROUND.md": local_bg}
        self.assertEqual([w for _, _, w in check.pointer_failures(texts)],
                         ["localrule.2.card has no pointer to its backgrounds: end it with Background: background.loop"])
        texts[".reverse-ponytail/WORKFLOW.md"] = local.replace("[the loop]", "[step 1]")
        self.assertIn("localrule.1.mat's pointer calls background.loop [step 1], but that section is [the loop]",
                      [w for _, _, w in check.pointer_failures(texts)])

    def test_a_pointer_to_a_section_that_does_not_exist(self):
        got = self.check(BG_CORE.replace("#background.start).\n- <a id=\"rule.gauge\"", "#background.begin).\n- <a id=\"rule.gauge\""))
        self.assertIn("background.begin is not defined in WORKFLOW-BACKGROUND.md", got)

    def test_an_anchor_not_alone_above_a_step_heading(self):
        for old, new in (('<a id="background.start"></a>\n\n## 1. Start', '<a id="background.start"></a>\n\nText.\n\n## 1. Start'),
                         ('<a id="background.start"></a>\n', '- <a id="background.start"></a>**background.start:** x\n'),
                         ('<a id="background.start"></a>\n', 'See <a id="background.start"></a> here.\n')):
            with self.subTest(new=new):
                self.assertIn(old, BG)
                self.assertTrue(any(w.startswith("anchor background.start is not alone on its line above a step heading")
                                    for w in self.check(bg=BG.replace(old, new))))

    def test_the_backgrounds_file_defines_no_rule(self):
        got = self.check(bg=BG + '\n- <a id="rule.stray"></a>**rule.stray:** Here.\n')
        self.assertIn("rule.stray is defined in a backgrounds file, which defines no rule: a rule is defined in WORKFLOW.md", got)

    def test_a_backgrounds_files_anchors_are_its_own(self):
        # The same step name in the core's file and a local one is no second definition.
        texts = {"WORKFLOW.md": BG_CORE, "WORKFLOW-BACKGROUND.md": BG,
                 ".reverse-ponytail/WORKFLOW.md": "# Local\n",
                 ".reverse-ponytail/WORKFLOW-BACKGROUND.md": '# Local backgrounds\n\n<a id="background.start"></a>\n\n## 1. Start\n'}
        self.assertNotIn("background.start", " ".join(w for _, _, w in check.failures(texts, {})))

    def test_this_repositorys_pointers_hold(self):
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
        texts = {}
        for p in ("plugin/core/WORKFLOW.md", "plugin/core/WORKFLOW-BACKGROUND.md", ".reverse-ponytail/WORKFLOW.md",
                  ".reverse-ponytail/WORKFLOW-BACKGROUND.md"):
            with open(os.path.join(root, p), encoding="utf-8") as f:
                texts[p] = f.read()
        self.assertEqual(check.pointer_failures(texts), [])
        # 27b gave 101 rules a pointer; #33's new rules, each learned from a case, have one too: 3 in 33c, 5 in 33d; 33e's rule.messagefile, and rule.breaks with its first case; 33f's two, and rule.offlinecopy with its first; rule.cuttrees with its first, from #33's learnings; rule.keys with its first (#39); core 0.13.0's three, rule.failingcheck, rule.replacecheck and rule.movesearch (#45, #51, #55); core 0.25.0's three, rule.askconflict, rule.leftout and rule.probecontrol (#86, #71 and #87, #66); core 0.27.0's three, rule.offerissue, rule.checkatentry and rule.coreupdate with its first (#89, #91, #99).
        self.assertEqual(sum(1 for line in texts["plugin/core/WORKFLOW.md"].split("\n") if " Background: [step " in line), 125)
        # 27d: this repository's own local rules point at its own local backgrounds, "The loop" among them; #32's
        # learnings add two, and #34's one; #39 deletes two; the learnings after core 0.13.0 add one,
        # those of 2026-12-16 two, those after #67 one, and those after #83 one; #88 adds localrule.57.proposalbatch;
        # the learnings after #28 and #49 add localrule.58.testparts; those after #98, localrule.59.noblanklines; those
        # after #100, localrule.60.unknownusers and localrule.61.whenneeded.
        local = texts[".reverse-ponytail/WORKFLOW.md"].split("\n")
        self.assertEqual(sum(1 for line in local if " Background: [" in line), 51)
        self.assertTrue(any("[the loop](WORKFLOW-BACKGROUND.md#background.loop)" in line for line in local))


class Modes(unittest.TestCase):
    """main on a throwaway repository: what is staged or committed, against HEAD or the parent."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.git("init", "-q")
        for path, text in GOOD.items():
            self.write("plugin/core/WORKFLOW.md" if path == "WORKFLOW.md" else path,
                       text.replace("../WORKFLOW.md", "../plugin/core/WORKFLOW.md"))
        self.write("tools/x/WORKFLOW.md", "[x](#rule.nowhere)\n")
        self.write("plugin/adapters/x.md", "[x](#rule.nowhere)\n")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "one")

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        r = subprocess.run(["git", "-C", self.root, *GIT, *args], capture_output=True, text=True, timeout=60,
                           env=split.clean_env())
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def write(self, path, text):
        os.makedirs(os.path.dirname(os.path.join(self.root, path)) or self.root, exist_ok=True)
        with open(os.path.join(self.root, path), "w", encoding="utf-8") as f:
            f.write(text)

    def run_check(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = check.main(list(argv), root=self.root)
        return code, out.getvalue()

    def test_staged_and_committed_trees_are_checked_against_the_one_before(self):
        self.assertEqual(self.run_check("--staged"), (0, ""))
        self.write("plugin/core/WORKFLOW.md", CORE.replace("- <a id=\"rule.gauge\"></a>**rule.gauge:** The gauge is read twice, as `rule.drybench` says.\n", ""))
        self.assertEqual(self.run_check("--staged")[0], 0)
        self.git("add", "plugin/core/WORKFLOW.md")
        code, out = self.run_check("--staged")
        self.assertEqual(code, 1)
        self.assertIn("WORKFLOW.md:4: rule.gauge, defined before, is no longer defined", out)
        self.assertIn("WORKFLOW.md:3: rule.gauge is not defined in this file", out)
        self.git("commit", "-q", "-m", "two")
        self.assertEqual(self.run_check("--commit", self.git("rev-parse", "HEAD").strip())[0], 1)
        self.assertEqual(self.run_check("--commit", self.git("rev-parse", "HEAD^").strip()), (0, ""))
        self.assertEqual(self.run_check("--bogus")[0], 2)
        self.assertEqual(self.run_check("--commit", "0" * 40)[0], 2)

    def test_the_files_it_reads_and_the_ones_it_skips(self):
        for path in ("docs/x.md", "drafts/p/WORKFLOW.md", "plugin/core/CHANGES.md", "plugin/core/WORKFLOW-BACKGROUND.md", "docs/sub/x.md"):
            self.write(path, "See `rule.nowhere`.\n")
        self.git("add", ".")
        code, out = self.run_check("--staged")
        self.assertEqual(code, 1)
        named = sorted(line.split(":", 1)[0] for line in out.splitlines())
        self.assertEqual(named, ["docs/x.md", "drafts/p/WORKFLOW.md", "plugin/core/CHANGES.md", "plugin/core/WORKFLOW-BACKGROUND.md"])


    LOOP = "# The loop\n\n| [loop.start](WORKFLOW.md#loop.start) | x | x |\n| [loop.settings](WORKFLOW.md#loop.settings) | x | x |\n\n- **rule.gauge:** Short.\n"

    def loop(self, text, start='<a id="loop.start"></a>\n## 1. loop.start - Start'):  # #94: LOOP.md, which every session loads, against WORKFLOW.md
        self.write("plugin/core/WORKFLOW.md", CORE.replace("## Settings", '- <a id="rule.mat"></a>**rule.mat:** Retired in core 0.2.0.\n\n'
                                                           + start + '\n\n<a id="loop.settings"></a>\n## loop.settings - Settings'))
        self.git("add", ".")
        self.git("commit", "-q", "--allow-empty", "-m", "the core")
        self.write("plugin/core/LOOP.md", text)
        self.git("add", ".")
        return self.run_check("--staged")[1].replace("plugin/core/LOOP.md", "LOOP").splitlines()

    def test_the_loop_and_the_core_that_agree_pass(self):
        self.assertEqual(self.loop(self.LOOP), [])

    def test_a_rule_the_loop_gives_in_short_that_is_gone_or_retired_is_named(self):
        self.assertEqual(self.loop(self.LOOP + "- **rule.mat:** Short.\n- **rule.nowhere:** Short.\n"),
                         ["LOOP:7: rule.mat is no live rule of WORKFLOW.md", "LOOP:8: rule.nowhere is no live rule of WORKFLOW.md"])

    def test_a_step_renamed_on_one_side_is_named_on_both(self):
        self.assertEqual(self.loop(self.LOOP, '<a id="loop.begin"></a>\n## 1. loop.begin - Start'),
                         ["LOOP:1: WORKFLOW.md's section loop.begin is not in the table of steps",
                          "LOOP:3: [loop.start](WORKFLOW.md#loop.start) is no link to a section of WORKFLOW.md"])

    def test_a_section_with_no_name_is_named(self):  # #98
        self.assertEqual(self.loop(self.LOOP, "## 1. Start"),
                         ["LOOP:1: WORKFLOW.md's section ## 1. Start has no name: ## <step>. loop.<name> - <title>",
                          "LOOP:3: [loop.start](WORKFLOW.md#loop.start) is no link to a section of WORKFLOW.md"])

    def test_a_section_with_no_anchor_of_its_name_is_named(self):  # #98
        says = ["LOOP:1: WORKFLOW.md's section loop.start has no <a id=\"loop.start\"></a> on the line above its heading"]
        for above in ("", '<a id="loop.begin"></a>\n', '<a id="loop.start"></a>\n\n'):
            with self.subTest(above):
                self.assertEqual(self.loop(self.LOOP, above + "## 1. loop.start - Start"), says)

    def test_a_section_named_by_anything_but_a_link_to_it_is_named(self):  # #98
        for said in ("[loop.start](#loop.start)", "[loop.stop](WORKFLOW.md#loop.stop)", "[start](WORKFLOW.md#loop.stop)", "`loop.start`", "loop.start"):
            with self.subTest(said):
                self.assertEqual(self.loop(self.LOOP + f"\nBack to {said} then.\n"), [f"LOOP:8: {said} is no link to a section of WORKFLOW.md"])
        self.assertEqual(self.loop(self.LOOP + "\nBack to [loop.start](WORKFLOW.md#loop.start), as the loop. Then on.\n"), [])

    def test_a_row_that_names_a_section_another_way_is_named(self):  # #98
        self.assertEqual(self.loop(self.LOOP.replace("[loop.start](WORKFLOW.md#loop.start)", "`loop.start`")),
                         ["LOOP:1: WORKFLOW.md's section loop.start is not in the table of steps",
                          "LOOP:3: `loop.start` is no link to a section of WORKFLOW.md"])
        self.assertEqual(self.loop(self.LOOP.replace("\n\n- **", "\n| `## 1. Start` | x | x |\n\n- **")),
                         ["LOOP:5: a row here names no section: | [loop.<name>](WORKFLOW.md#loop.<name>) | <when> | <end> |"])

    def test_a_link_of_the_core_to_a_section_it_does_not_have_is_named(self):  # #98
        start = 'To [loop.start](#loop.start) and [loop.stop](#loop.stop).\n\n<a id="loop.start"></a>\n## 1. loop.start - Start'
        self.assertEqual(self.loop(self.LOOP, start), ["LOOP:1: WORKFLOW.md links to #loop.stop, which no section of it has"])

    def test_a_name_two_sections_have_is_named(self):  # #98
        two = '<a id="loop.start"></a>\n## 1. loop.start - Start\n\n<a id="loop.start"></a>\n## B. loop.start - Other'
        self.assertEqual(self.loop(self.LOOP, two), ["LOOP:1: WORKFLOW.md has two sections named loop.start"])

    def test_a_line_of_the_loop_the_check_cannot_read_is_named(self):
        self.assertEqual(self.loop(self.LOOP.replace("- **rule.gauge:**", "## At any moment\n\n- **rule.gauge**:")),
                         ["LOOP:8: a line here is a rule in short: - **rule.<name>:** <its words>"])
        self.assertEqual(self.loop(self.LOOP.replace("#loop.start) | x |", "#loop.start) | |")),
                         ["LOOP:1: WORKFLOW.md's section loop.start is not in the table of steps"])

    def test_the_loop_past_its_size_is_named(self):
        room = 8192 - len(self.LOOP)
        self.assertEqual(self.loop(self.LOOP + "x" * room), [])
        self.assertEqual(len(self.loop(self.LOOP + "x" * (room + 1))), 1)

    def test_a_rule_changed_with_no_changelog_line_fails_the_commit(self):
        core = "<!-- reverse-ponytail core 0.1.0 -->\n" + CORE
        self.write("plugin/core/WORKFLOW.md", core)
        self.git("add", ".")
        self.git("commit", "-q", "-m", "versioned")
        self.write("plugin/core/WORKFLOW.md", core.replace("0.1.0", "0.2.0").replace("read twice,", "read three times,"))
        self.write("plugin/core/CHANGES.md", "# Changes\n\n## 0.2.0\n\n- Changed [rule.drybench](WORKFLOW.md#rule.drybench): x.\n")
        self.git("add", ".")
        code, out = self.run_check("--staged")
        self.assertEqual(code, 1)
        self.assertIn("rule.gauge changed in the core, and no line under 0.2.0 names it", out)

    def test_a_changelog_line_out_of_its_form_fails_the_commit(self):
        self.write("plugin/core/CHANGES.md", "# Changes\n\n## 0.2.0\n\n- Changed the gauge's wording.\n")
        self.git("add", ".")
        code, out = self.run_check("--staged")
        self.assertEqual(code, 1)
        self.assertIn("CHANGES.md:5: a Changed line under 0.2.0 has no rule., setting. or adapter. key", out)


CHANGES = """# Changes

From 0.2.0 on, each line names its key first; this paragraph names [rule.gauge](WORKFLOW.md#rule.gauge) freely.

## 0.3.0

- Retired [rule.gauge](WORKFLOW.md#rule.gauge): read once now, as [rule.drybench](WORKFLOW.md#rule.drybench) says. From reverse-ponytail#9.
- Background [rule.drybench](WORKFLOW.md#rule.drybench): a case added. From reverse-ponytail#9.

## 0.2.0

Added [setting.benchmat](WORKFLOW.md#setting.benchmat): the mat. From reverse-ponytail#5.

```markdown
- Changed the example in a fence is not read.
```

## 0.1.0 (unreleased)

Every rule is new. Changed nothing; Added [rule.gauge](WORKFLOW.md#rule.gauge) and the rest.
"""


class Changelog(unittest.TestCase):
    """5a: CHANGES.md's line form, which the session-start update check reads (#5, part 1)."""

    def broken(self, old, new):
        self.assertIn(old, CHANGES)
        return check.changelog_failures(CHANGES.replace(old, new, 1))

    def test_a_changelog_in_its_form_passes(self):
        self.assertEqual(check.changelog_failures(CHANGES), [])

    def test_this_repositorys_changelog_passes(self):
        with open(os.path.join(split.ROOT, "plugin/core/CHANGES.md"), encoding="utf-8") as f:
            self.assertEqual(check.changelog_failures(f.read()), [])

    def test_a_line_with_no_key_fails_naming_its_line(self):
        got = self.broken("Background [rule.drybench](WORKFLOW.md#rule.drybench): a case", "Background: a case")
        self.assertEqual(got, [(8, "a Background line under 0.3.0 has no rule., setting. or adapter. key as its first link, "
                                   "written [key](WORKFLOW.md#key)")])

    def test_a_key_named_after_the_first_words_is_not_the_lines_key(self):
        got = self.broken("- Retired [rule.gauge](WORKFLOW.md#rule.gauge): read", "- Retired the old way, [rule.gauge](WORKFLOW.md#rule.gauge): read")
        self.assertEqual([n for n, _ in got], [7])

    def test_a_link_whose_text_and_anchor_differ_fails(self):
        got = self.broken("[setting.benchmat](WORKFLOW.md#setting.benchmat): the mat", "[setting.benchmat](WORKFLOW.md#setting.mat): the mat")
        self.assertEqual([n for n, _ in got], [12])

    def test_a_key_that_names_no_rule_setting_or_adapter_fails(self):
        got = self.broken("- Background [rule.drybench](WORKFLOW.md#rule.drybench)", "- Background [localrule.1.mat](WORKFLOW.md#localrule.1.mat)")
        self.assertEqual([n for n, _ in got], [8])

    def test_a_newer_version_with_no_line_fails(self):
        got = self.broken("Added [setting.benchmat](WORKFLOW.md#setting.benchmat): the mat. From reverse-ponytail#5.", "The mat was added.")
        self.assertEqual(got, [(10, "version 0.2.0 has no Added, Changed, Retired or Background line")])

    def test_a_heading_that_is_no_version_ends_the_version_above(self):
        got = check.changelog_failures(CHANGES.replace("```markdown", "## Notes\n\nChanged nothing.\n\n```markdown"))
        self.assertEqual(got, [])
        got = check.changelog_failures("# Changes\n\n## 0.2.0\n\n## Notes\n\n- Changed the wording.\n")
        self.assertEqual(got, [(3, "version 0.2.0 has no Added, Changed, Retired or Background line")])

    def test_version_0_1_0_and_its_short_spelling_are_free_text(self):
        self.assertEqual(check.changelog_failures(CHANGES.replace("## 0.1.0 (unreleased)", "## 0.1")), [])
        self.assertEqual(check.changelog_failures("# Changes\n\n## 0.1.0\n\nChanged everything.\n"), [])

    def test_windows_line_endings_read_the_same(self):
        self.assertEqual(check.changelog_failures(CHANGES.replace("\n", "\r\n")), [])
        got = check.changelog_failures(CHANGES.replace("Background [rule.drybench](WORKFLOW.md#rule.drybench): a case",
                                                        "Background: a case").replace("\n", "\r\n"))
        self.assertEqual([n for n, _ in got], [8])


class Unlogged(unittest.TestCase):
    """#33: a rule the core changes is named in CHANGES.md under its raised version."""

    BASE = ('<!-- reverse-ponytail core 0.1.0 -->\n# The loop\n\n'
            '- <a id="rule.one"></a>**rule.one:** One.\n- <a id="rule.two"></a>**rule.two:** Two.\n')
    NOW = BASE.replace("0.1.0", "0.2.0").replace("**rule.one:** One.", "**rule.one:** One, and more.")
    LOG = "# Changes\n\n## 0.2.0\n\n- Changed [rule.one](WORKFLOW.md#rule.one): more. From reverse-ponytail#1.\n\n## 0.1.0\n"

    def test_a_changed_rule_its_version_names_passes(self):
        self.assertEqual(check.unlogged(self.NOW, self.LOG, self.BASE), [])

    def test_a_changed_rule_no_line_names_fails(self):
        got = check.unlogged(self.NOW.replace("Two.", "Two, too."), self.LOG, self.BASE)
        self.assertEqual(got, [("plugin/core/CHANGES.md", 1, "rule.two changed in the core, and no line under 0.2.0 names it")])

    POINTED = " Background: [step 1](WORKFLOW-BACKGROUND.md#background.takeissue)."

    def test_a_pointer_alone_named_as_a_code_span_of_a_background_line_passes(self):
        log = self.LOG.replace("From reverse-ponytail#1.", "From reverse-ponytail#1.\n- Background [rule.one](WORKFLOW.md#rule.one), `rule.two`: cases.")
        self.assertEqual(check.unlogged(self.NOW.replace("Two.", "Two." + self.POINTED), log, self.BASE), [])

    def test_changed_words_named_only_in_a_background_line_fail(self):
        # The update check reads no Background line, so a local rule naming rule.two would not be listed.
        log = self.LOG.replace("From reverse-ponytail#1.", "From reverse-ponytail#1.\n- Background [rule.two](WORKFLOW.md#rule.two): a case.")
        got = check.unlogged(self.NOW.replace("Two.", "Two, too." + self.POINTED), log, self.BASE)
        self.assertEqual(len(got), 1)
        self.assertIn("rule.two's words changed in the core, and no Added, Changed or Retired line under 0.2.0 has it as its first key", got[0][2])

    def test_changed_words_named_only_after_another_key_fail(self):
        # The update check reads a line's first key alone (load.changed_keys).
        log = self.LOG.replace("): more.", "): more, like `rule.two`.")
        got = check.unlogged(self.NOW.replace("Two.", "Two, too."), log, self.BASE)
        self.assertEqual(len(got), 1)
        self.assertIn("rule.two's words changed", got[0][2])

    def test_an_added_rule_named_only_in_a_background_line_fails(self):
        now = self.NOW.replace("Two.\n", "Two.\n- <a id=\"rule.three\"></a>**rule.three:** Three.\n")
        log = self.LOG.replace("From reverse-ponytail#1.", "From reverse-ponytail#1.\n- Background [rule.three](WORKFLOW.md#rule.three): a case.")
        got = check.unlogged(now, log, self.BASE)
        self.assertEqual(len(got), 1)
        self.assertIn("rule.three's words changed", got[0][2])

    def test_a_pointer_that_names_one_more_step_is_a_pointer_alone(self):
        base = self.BASE.replace("Two.", "Two." + self.POINTED)
        now = self.NOW.replace("Two.", "Two." + self.POINTED.replace(").", "), [step 2](WORKFLOW-BACKGROUND.md#background.writeplan)."))
        log = self.LOG.replace("From reverse-ponytail#1.", "From reverse-ponytail#1.\n- Background [rule.two](WORKFLOW.md#rule.two): a case in step 2.")
        self.assertEqual(check.unlogged(now, log, base), [])

    def test_a_pointer_alone_named_in_no_line_fails(self):
        got = check.unlogged(self.NOW.replace("Two.", "Two." + self.POINTED), self.LOG, self.BASE)
        self.assertEqual(got, [("plugin/core/CHANGES.md", 1, "rule.two changed in the core, and no line under 0.2.0 names it")])

    def test_a_rule_named_under_an_older_version_only_fails(self):
        log = "# Changes\n\n## 0.2.0\n\n- Changed [rule.two](WORKFLOW.md#rule.two): x.\n\n## 0.1.0\n\n- Added [rule.one](WORKFLOW.md#rule.one): x.\n"
        self.assertEqual(len(check.unlogged(self.NOW, log, self.BASE)), 1)

    def test_an_added_or_retired_rule_counts(self):
        now = self.NOW.replace("- <a id=\"rule.two\"></a>**rule.two:** Two.\n", "- <a id=\"rule.three\"></a>**rule.three:** Three.\n")
        got = [w for _, _, w in check.unlogged(now, self.LOG, self.BASE)]
        self.assertEqual(sorted(got), ["rule.three changed in the core, and no line under 0.2.0 names it",
                                       "rule.two changed in the core, and no line under 0.2.0 names it"])

    def test_a_tree_several_versions_on_reads_each_newer_section(self):
        now = self.NOW.replace("0.2.0", "0.3.0").replace("Two.", "Two, too.")
        log = self.LOG.replace("## 0.2.0", "## 0.3.0\n\n- Changed [rule.two](WORKFLOW.md#rule.two): too.\n\n## 0.2.0")
        self.assertEqual(check.unlogged(now, log, self.BASE), [])

    def test_a_change_with_the_version_not_raised_fails(self):
        got = check.unlogged(self.NOW.replace("0.2.0", "0.1.0"), self.LOG, self.BASE)
        self.assertEqual(got, [("plugin/core/WORKFLOW.md", 1, "rule.one changed, and the core's version is not raised")])

    def test_four_number_versions_are_read_as_raised(self):
        # #61: a core going from 0.13.0.108 to 0.14.0.112 reads the 0.14.0.112 section.
        base = self.BASE.replace("0.1.0", "0.13.0.108")
        now = self.NOW.replace("0.2.0", "0.14.0.112")
        log = self.LOG.replace("## 0.2.0", "## 0.14.0.112").replace("## 0.1.0", "## 0.13.0.108")
        self.assertEqual(check.unlogged(now, log, base), [])
        got = check.unlogged(now.replace("Two.", "Two, too."), log, base)
        self.assertEqual(got, [("plugin/core/CHANGES.md", 1, "rule.two changed in the core, and no line under 0.14.0.112 names it")])

    def test_no_rule_changed_needs_nothing(self):
        self.assertEqual(check.unlogged(self.BASE.replace("# The loop", "# The loop, read"), None, self.BASE), [])
        self.assertEqual(check.unlogged(self.NOW, None, None), [])


if __name__ == "__main__":
    unittest.main()
