"""3n: the mapping table, docs/sources.md, and the retention check's comparison of it (#3's plan, "The mapping table")."""

import io
import os
import unittest
from unittest import mock

import split
from tests.test_check import CheckCase

CORE = """<!-- core -->

# The core

An opening.

## The loop

1. **Start.**

## 1. Start

- <a id="rule.drybench"></a>**rule.drybench:** The lid is opened on a dry bench.
- <a id="rule.keys"></a>**rule.keys:** Keys are named.
- <a id="rule.lonely"></a>**rule.lonely:** Nothing came here.

```markdown
- <a id="rule.fenced"></a>**rule.fenced:** An example.
```

### Where these come from

- **The bench.** A drop, as `- <a id="rule.quoted"></a>**rule.quoted:**` shows.

## 2. Measure

- <a id="rule.gauge"></a>**rule.gauge:** The gauge is read.

## Settings and adapters

- <a id="setting.benchmat"></a>**setting.benchmat:** what the bench stands on.
"""
SOURCES = {"one": {"key": "aa", "file": "WORKFLOW.md", "pin": "1111111"},
           "two": {"key": "bb", "file": "WORKFLOW.md", "pin": "2222222"}}


def e(key, outcome, target=None, detail=None, why=None):
    return {"id": key, "outcome": outcome, "target": target, "detail": detail, "why": why}


class RowsAndRender(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.dict(split.SOURCES, SOURCES, clear=True)
        patch.start()
        self.addCleanup(patch.stop)

    def table(self, one=(), two=(), core=CORE):
        return split.rows({"one": list(one), "two": list(two)}, core)

    def test_a_sections_name_changes_no_row(self):  # #98
        named = CORE.replace("## 1. ", "## 1. loop.start - ").replace("## Settings", "## loop.settings - Settings")
        self.assertNotEqual(named, CORE)
        kept = [e("aa.step.1.heading.1", "kept", "WORKFLOW.md#1. Start")]
        self.assertEqual(self.table(kept, core=named), self.table(kept))

    def row(self, table, label):
        for _, lines in table["steps"]:
            for line in lines:
                if line[0] == label:
                    return line
        raise AssertionError(f"no row {label}")

    def test_a_merged_piece_counts_where_its_merges_end(self):
        t = self.table([e("aa.rule.1.1.s1", "kept", "rule.drybench"), e("aa.step.1.paragraph.1.s1", "merged", "aa.rule.1.1.s1")],
                       [e("bb.rule.1.1.s1", "merged", "aa.step.1.paragraph.1.s1")])
        _, link, origin, counts = self.row(t, "rule.drybench")
        self.assertEqual((counts["kept"], counts["merged"]), (1, 2))
        self.assertEqual(origin, "`aa.rule.1.1`; `aa.step.1`: paragraphs; `bb.rule.1.1`")
        self.assertEqual(link, "../plugin/core/WORKFLOW.md#rule.drybench")
        self.assertIn("| [rule.drybench](../plugin/core/WORKFLOW.md#rule.drybench) | `aa.rule.1.1`; `aa.step.1`: paragraphs; "
                      "`bb.rule.1.1` | 1 | 0 | 0 | 0 | 2 |", split.render(t))

    def test_a_cycle_of_merges_ends_and_counts_each_piece_once(self):
        t = self.table([e("aa.rule.1.1.s1", "merged", "aa.rule.1.2.s1"), e("aa.rule.1.2.s1", "merged", "aa.rule.1.1.s1")])
        self.assertEqual(sum(c["merged"] for _, _, _, c in t["other"]), 2)

    def test_made_general_counts_under_its_rule_and_again_under_its_detail(self):
        t = self.table([e("aa.rule.1.1.s1", "made general", "rule.drybench", "setting.benchmat", "w"),
                        e("aa.rule.1.2.s1", "made general", "rule.gauge", "drafts/one/WORKFLOW.md#localrule.2.gauge", "w"),
                        e("aa.rule.2.1.s1", "held for a project", "drafts/one/WORKFLOW.md#localrule.10.later", None, "w"),
                        e("aa.rule.2.1.s2", "converted", "drafts/one/WORKFLOW.md#Settings", None, "w"),
                        e("aa.rule.2.1.s3", "kept", "drafts/one/WORKFLOW.md#Settings"),
                        e("aa.rule.2.1.s4", "reworded", "drafts/one/WORKFLOW.md#Settings", None, "w")])
        self.assertEqual(self.row(t, "rule.drybench")[3]["made general"], 1)
        self.assertEqual(self.row(t, "rule.gauge")[3]["made general"], 1)
        self.assertEqual([(l, c["made general"]) for l, _, _, c in t["settings"]], [("setting.benchmat", 1)])
        (path, lines), = t["drafts"]
        self.assertEqual(path, "drafts/one/WORKFLOW.md")
        self.assertEqual([(l, k, c["held for a project"], c["made general"], c["converted"]) for l, k, _, c in lines], [
            ("Settings", None, 0, 0, 1),
            ("localrule.2.gauge", "../drafts/one/WORKFLOW.md#localrule.2.gauge", 0, 1, 0),
            ("localrule.10.later", "../drafts/one/WORKFLOW.md#localrule.10.later", 1, 0, 0)])
        text = split.render(t)
        self.assertIn("| [rule.gauge](../plugin/core/WORKFLOW.md#rule.gauge) | `aa.rule.1.2` | 0 | 0 | 1 | 0 | 0 |", text)
        self.assertIn("| [setting.benchmat](../plugin/core/WORKFLOW.md#setting.benchmat) | 1 | `aa.rule.1.1` |", text)
        self.assertIn("| Place | From | Held for a project | Kept | Reworded | Made general | Converted | Merged |", text)
        self.assertIn("| Settings | `aa.rule.2.1` | 0 | 1 | 1 | 0 | 1 | 0 |", text)
        self.assertIn("| [localrule.10.later](../drafts/one/WORKFLOW.md#localrule.10.later) | `aa.rule.2.1` "
                      "| 1 | 0 | 0 | 0 | 0 | 0 |", text)

    def test_every_place_of_the_core_has_a_row_in_its_order(self):
        t = self.table()
        self.assertEqual([(name, [l for l, _, _, _ in lines]) for name, lines in t["steps"]], [
            ("Before the steps", ["The opening", "The loop"]),
            ("1. Start", ["Its heading", "rule.drybench", "rule.keys", "rule.lonely", "Where these come from"]),
            ("2. Measure", ["Its heading", "rule.gauge"])])
        self.assertEqual(self.row(t, "rule.lonely")[2], "No source piece")
        self.assertIn("#3's comment", self.row(t, "rule.keys")[2])
        self.assertEqual([l for l, _, _, _ in t["settings"]], ["setting.benchmat"])

    def test_pieces_at_sections_and_at_targets_the_core_does_not_lay_out(self):
        t = self.table([e("aa.step.1.background.1.s1", "kept", "WORKFLOW.md#1. Start / Where these come from"),
                        e("aa.step.1.heading.1", "kept", "WORKFLOW.md#1. Start"),
                        e("aa.loop.1.s1", "reworded", "WORKFLOW.md#The loop", None, "w"),
                        e("aa.rule.2.1.s1", "kept", "WORKFLOW.md#Nowhere")])
        self.assertEqual(self.row(t, "Where these come from")[2], "`aa.step.1`: backgrounds")
        self.assertEqual(self.row(t, "Its heading")[3]["kept"], 1)
        self.assertEqual(self.row(t, "The loop")[3]["reworded"], 1)
        self.assertEqual([(l, c["kept"]) for l, _, _, c in t["other"]], [("WORKFLOW.md#Nowhere", 1)])
        self.assertIn("## Other targets", split.render(t))

    def test_backgrounds_in_their_own_file_keep_their_steps_rows(self):
        # #27: a step's "Where these come from" read from the backgrounds file stays under its step,
        # and that file's opening is a place of its own, not an "Other target".
        core = CORE.replace(CORE[CORE.index("### Where these come from"):CORE.index("## 2. Measure")], "")
        backgrounds = ("# Backgrounds\n\nWhere the bullets came from.\n\n## 1. Start\n\n### Where these come from\n\n"
                       "- **The bench.** A drop.\n")
        t = split.rows({"one": [e("aa.step.1.background.1.s1", "kept", split.BACKGROUNDS + "#1. Start / Where these come from"),
                                e("aa.step.1.paragraph.1.s1", "kept", split.BACKGROUNDS + "#")], "two": []},
                       core, backgrounds)
        self.assertEqual([(name, [l for l, _, _, _ in lines]) for name, lines in t["steps"]], [
            ("Before the steps", ["The opening", "The loop", "The backgrounds' opening"]),
            ("1. Start", ["Its heading", "rule.drybench", "rule.keys", "rule.lonely", "Where these come from"]),
            ("2. Measure", ["Its heading", "rule.gauge"])])
        self.assertEqual(self.row(t, "Where these come from")[3]["kept"], 1)
        self.assertEqual(self.row(t, "The backgrounds' opening")[3]["kept"], 1)
        self.assertEqual(t["other"], [])

    def test_dropped_pieces_are_listed_with_their_why(self):
        self.assertIn("None: every piece of both sources has a place above.", split.render(self.table()))
        text = split.render(self.table([e("aa.rule.2.1.s1", "dropped", why="a | b")]))
        self.assertIn("| `aa.rule.2.1.s1` | a \\| b |", text)

    def test_pending_pieces_have_no_place_and_are_said_to_be_pending(self):
        t = self.table([e("aa.rule.1.1.s1", "pending")])
        self.assertEqual(t["other"], [])
        self.assertIn("None dropped. Still pending: 1.", split.render(t))

    def test_totals_by_source_and_outcome(self):
        t = self.table([e("aa.rule.1.1.s1", "kept", "rule.drybench"), e("aa.rule.1.2.s1", "pending")],
                       [e("bb.rule.1.1.s1", "dropped", why="w")])
        self.assertEqual([(n, pin, total, c["kept"], c["pending"], c["dropped"]) for n, pin, total, c in t["totals"]],
                         [("one", "1111111", 2, 1, 1, 0), ("two", "2222222", 1, 0, 0, 1)])
        self.assertIn("| one's WORKFLOW.md | `1111111` | 2 | 1 |", split.render(t))


class TheComparison(CheckCase):
    def test_not_yet_added_it_is_not_checked(self):
        self.assertPasses()

    def test_written_it_passes_and_edited_by_hand_it_fails(self):
        self.repos.map()
        self.assertPasses("--staged")
        path = os.path.join(self.repos.root, split.MAPPING)
        with open(path, "a", encoding="utf-8") as f:
            f.write("A line of my own.\n")
        self.repos.stage(split.MAPPING)
        self.assertFails("docs/sources.md: differs from what split.py mapping writes", "--staged")

    def test_an_outcome_or_a_core_rule_changed_without_it_fails(self):
        self.repos.map()
        self.outcome("aa.rule.1.1.s1", outcome="kept", target="rule.drybench")
        self.assertFails("docs/sources.md: differs", "--staged")
        self.repos.map()
        self.assertPasses("--staged")
        with open(os.path.join(self.repos.root, "plugin/core/WORKFLOW.md"), "a", encoding="utf-8") as f:
            f.write("- <a id=\"setting.newone\"></a>**setting.newone:** a new setting.\n")
        self.repos.stage(".")
        self.assertFails("docs/sources.md: differs", "--staged")

    def test_it_reads_the_tree_it_checks_not_the_disk(self):
        def disk(path, text):
            with open(os.path.join(self.repos.root, path), "w", encoding="utf-8") as f:
                f.write(text)
        self.repos.map()
        disk(split.MAPPING, "Not what was staged.\n")
        self.assertPasses("--staged")
        self.repos.map()
        before = self.repos.rows("one")
        self.outcome("aa.rule.1.1.s1", outcome="kept", target="rule.drybench")
        self.repos.save("one", before)
        self.assertFails("docs/sources.md: differs", "--staged")
        self.repos.stage(".")
        self.assertPasses("--staged")
        with open(os.path.join(self.repos.root, "plugin/core/WORKFLOW.md"), encoding="utf-8") as f:
            core = f.read()
        disk("plugin/core/WORKFLOW.md", core + "- <a id=\"setting.newone\"></a>**setting.newone:** a new setting.\n")
        self.repos.stage("plugin/core/WORKFLOW.md")
        disk("plugin/core/WORKFLOW.md", core)
        self.assertFails("docs/sources.md: differs", "--staged")

    def test_a_commit_is_compared_as_it_was_committed(self):
        self.repos.map()
        self.repos.commit()
        self.assertPasses("--commit", "HEAD")
        self.outcome("aa.rule.1.1.s1", outcome="kept", target="rule.drybench")
        self.repos.commit()
        self.repos.map()
        self.assertFails("docs/sources.md: differs", "--commit", "HEAD")

    def test_gone_from_the_tree_once_in_head(self):
        self.repos.map()
        self.repos.commit()
        os.remove(os.path.join(self.repos.root, split.MAPPING))
        self.repos.stage(".")
        self.assertFails("docs/sources.md: in HEAD, gone from the tree", "--staged")

    def test_missing_at_the_release(self):
        self.assertFails("docs/sources.md: missing at the release", "--staged", "--release")

    def test_the_command_writes_it(self):
        code = split.main(["mapping"], root=self.repos.root, out=io.StringIO())
        self.assertEqual(code, 0)
        with open(os.path.join(self.repos.root, split.MAPPING), encoding="utf-8") as f:
            self.assertTrue(f.read().startswith("# Where the core's rules come from\n"))
        self.repos.stage(split.MAPPING)
        self.assertPasses("--staged")


if __name__ == "__main__":
    unittest.main()
