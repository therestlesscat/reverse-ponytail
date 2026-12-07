"""0d: the check of outcomes (#2's plan, "Checks" 1 to 11 of the check)."""

import os
import unittest
from unittest import mock

import split
from tests.repos import Repos, git

CORE = """# The core

## 1. Start

- <a id="rule.drybench"></a>**rule.drybench:** The lid is opened on a dry bench.
- <a id="rule.gauge"></a>**rule.gauge:** The gauge is read twice; the card is filled in, signed, and filed.
- <a id="rule.other"></a>**rule.other:** Something else entirely.

## Settings and adapters

- <a id="setting.benchmat"></a>**setting.benchmat:** what the bench stands on.
- <a id="setting.lever"></a>**setting.lever:** which lever opens the lid.
"""

BACKGROUNDS = """# Backgrounds

## 1. Start

### Where these come from

- **The bench.** A drop reached the gauge once.

### Notes

- **Notes.** Its reading drifted.

## 2. Measure

### Where these come from

- **Other.** Something else again.
"""

DRAFT = """# A project's draft

## Settings

- Bench mat ([setting.benchmat](../../WORKFLOW.md#setting.benchmat)): a rubber mat.
- Lever ([setting.lever](../../WORKFLOW.md#setting.lever)): the left one.

## 1. Start

- <a id="localrule.1.bench"></a>**localrule.1.bench:** One afternoon gave both.
- <a id="rule.bench"></a>**rule.bench:** One afternoon gave both.
"""


class CheckCase(unittest.TestCase):
    def setUp(self):
        self.repos = Repos()
        self.repos.write("WORKFLOW.md", CORE)
        self.repos.write("WORKFLOW-BACKGROUND.md", BACKGROUNDS)
        self.repos.write("drafts/one/WORKFLOW.md", DRAFT)
        self.repos.new_ledgers()
        self.repos.stage(".")

    def tearDown(self):
        self.repos.close()

    def outcome(self, key, **fields):
        self.repos.set(key, **fields)
        self.repos.stage(".")

    def assertPasses(self, *argv):
        code, out = self.repos.check(*argv)
        self.assertEqual(code, 0, out)

    def assertFails(self, words, *argv):
        code, out = self.repos.check(*argv)
        self.assertEqual(code, 1, out)
        self.assertIn(words, out)
        return out


class TheFourNamedBreaks(CheckCase):
    def test_pending_ledgers_pass(self):
        self.assertPasses()

    # Check 1.
    def test_kept_sentence_deleted_from_its_target(self):
        self.outcome("aa.rule.1.1.s1", outcome="kept", target="rule.drybench")
        self.assertPasses()
        self.repos.write("WORKFLOW.md", CORE.replace("The lid is opened on a dry bench.", "The lid is opened."))
        self.assertFails("aa.rule.1.1.s1 (aa.line.5): kept, but rule.drybench does not hold its text")

    # Check 2.
    def test_kept_piece_moved_under_another_rule(self):
        self.outcome("aa.rule.1.1.s1", outcome="kept", target="rule.drybench")
        moved = CORE.replace("**rule.drybench:** The lid is opened on a dry bench.", "**rule.drybench:** Gone.")
        moved = moved.replace("Something else entirely.", "The lid is opened on a dry bench.")
        self.repos.write("WORKFLOW.md", moved)
        self.assertFails("kept, but rule.drybench does not hold its text")

    # Check 3.
    def test_targets_that_name_nothing(self):
        cases = [
            ("aa.rule.1.1.s1", dict(outcome="kept", target="rule.nothing"), "core rule rule.nothing is found in no"),
            ("aa.rule.1.1.s1", dict(outcome="reworded", target="WORKFLOW.md#Nope", why="w"), "does not exist"),
            ("aa.rule.1.1.s1", dict(outcome="merged", target="bb.rule.9.9.s1"), "no piece of either ledger"),
            ("aa.rule.1.1.s1", dict(outcome="held for a project", target="drafts/one/WORKFLOW.md#localrule.9.x"),
             "draft rule"),
        ]
        for key, fields, words in cases:
            with self.subTest(fields=fields):
                self.repos.new_ledgers()
                self.outcome(key, **fields)
                self.assertFails(words)

    # Check 4.
    def test_outcome_set_back_to_pending(self):
        self.outcome("aa.rule.1.1.s1", outcome="kept", target="rule.drybench")
        self.repos.commit()
        self.outcome("aa.rule.1.1.s1", outcome="pending", target=None)
        self.assertFails("aa.rule.1.1.s1 (aa.line.5): set back to pending from kept")


class SourcesAndLedgers(CheckCase):
    # Check 5.
    def test_pin_not_in_its_clone(self):
        with mock.patch.dict(split.SOURCES["one"], pin="0" * 40):
            code, out = self.repos.check()
        self.assertEqual(code, 2)
        self.assertIn(f"pin {'0' * 40} is not a commit", out)

    def test_clone_read_with_the_hook_variables_set(self):
        dot_git = os.path.join(self.repos.root, ".git")
        with mock.patch.dict(os.environ, {"GIT_DIR": dot_git, "GIT_INDEX_FILE": os.path.join(dot_git, "index")}):
            self.assertPasses("--staged")

    # Check 6.
    def test_ledger_and_source_that_differ(self):
        rows = self.repos.rows("one")
        cases = {
            "an entry with no piece": lambda r: r.append(dict(r[3], id="aa.rule.9.9.s1")),
            "a piece with no entry": lambda r: r.pop(3),
            "in the ledger": lambda r: r[3].update(hash="0" * 16),
            "quote kinds for": lambda r: r[3].update(kinds=["unmarked"]),
            "ledger splitter": lambda r: r[0].update(splitter=0),
        }
        for words, edit in cases.items():
            with self.subTest(words=words):
                changed = [dict(r) for r in rows]
                edit(changed)
                self.repos.save("one", changed)
                self.assertFails(words)

    # Check 9.
    def test_ledger_deleted_from_the_tree(self):
        self.repos.commit()
        os.remove(os.path.join(self.repos.root, self.repos.ledger_path("one")))
        self.assertFails("a ledger in HEAD is gone from the tree")

    def test_first_ledgers_are_checked_whole_when_staged(self):
        self.assertPasses("--staged")
        self.repos.set("aa.rule.1.1.s1", hash="0" * 16)
        self.repos.stage(".")
        self.assertFails("in the ledger", "--staged")


class Outcomes(CheckCase):
    # Check 7.
    def test_outcomes_missing_what_they_need(self):
        cases = [
            (dict(outcome="dropped"), "dropped with no answer"),
            (dict(outcome="dropped", answer="#2, round 1"), "dropped with no why"),
            (dict(outcome="reworded", target="rule.drybench"), "reworded with no why"),
            (dict(outcome="made general", target="rule.drybench", why="w"), "made general with no detail"),
            (dict(outcome="made general", target="rule.drybench", why="w", detail="setting.nothing"),
             "detail setting.nothing is not in"),
            (dict(outcome="changed upstream"), "changed upstream, but its source still holds this piece"),
            (dict(outcome="moved"), "unknown outcome"),
        ]
        for fields, words in cases:
            with self.subTest(fields=fields):
                self.repos.new_ledgers()
                self.outcome("aa.rule.1.1.s1", **fields)
                self.assertFails(words)

    def test_outcomes_with_what_they_need_pass(self):
        self.outcome("aa.rule.1.1.s1", outcome="made general", target="rule.drybench", why="w", detail="setting.benchmat")
        self.outcome("aa.rule.1.2.s1.c1", outcome="converted", target="WORKFLOW.md#1. Start", why="w")
        self.outcome("aa.step.1.background.2.s2", outcome="held for a project",
                     target="drafts/one/WORKFLOW.md#localrule.1.bench")
        self.outcome("aa.rule.2.1.s1", outcome="dropped", answer="#2, round 1", why="w")
        self.assertPasses()

    # Check 8.
    def test_merges_that_fail(self):
        cases = [
            (dict(outcome="merged", target="aa.rule.1.2.s1.c1"), {}, "not the same text or the same rule"),
            (dict(outcome="merged", target="bb.rule.1.1.s1"), {}, "whose outcome is pending"),
            (dict(outcome="merged", target="bb.step.1.background.1.s2"),
             {"bb.step.1.background.1.s2": dict(outcome="dropped", answer="a", why="w")}, "whose outcome is dropped"),
        ]
        for fields, other, words in cases:
            with self.subTest(fields=fields):
                self.repos.new_ledgers()
                for k, f in other.items():
                    self.outcome(k, **f)
                self.outcome("aa.rule.1.1.s1", **fields)
                self.assertFails(words)
        self.repos.new_ledgers()
        self.outcome("bb.rule.1.1.s1", outcome="kept", target="rule.drybench")
        self.outcome("aa.rule.2.1.s1", outcome="merged", target="bb.rule.1.1.s1")
        self.assertFails("not the same text or the same rule")

    def test_merges_that_pass(self):
        self.outcome("aa.rule.1.1.s1", outcome="kept", target="rule.drybench")
        self.outcome("bb.rule.1.1.s1", outcome="merged", target="aa.rule.1.1.s1")
        self.outcome("aa.step.1.heading.2", outcome="kept", target="WORKFLOW-BACKGROUND.md#1. Start / Where these come from")
        self.outcome("bb.step.1.heading.2", outcome="merged", target="aa.step.1.heading.2")
        self.outcome("aa.step.1.paragraph.1.s1", outcome="converted", target="WORKFLOW.md#1. Start", why="w")
        self.outcome("aa.step.2.paragraph.1.s1", outcome="merged", target="aa.step.1.paragraph.1.s1")
        self.assertPasses()


class Targets(CheckCase):
    # Check 10.
    def test_kept_in_a_section(self):
        target = "WORKFLOW-BACKGROUND.md#1. Start / Where these come from"
        self.outcome("aa.step.1.background.1.s2", outcome="kept", target=target)
        self.assertPasses()
        self.outcome("aa.step.1.background.1.s2", target="WORKFLOW-BACKGROUND.md#2. Measure / Where these come from")
        self.assertFails("does not hold its text")
        self.outcome("aa.step.1.background.1.s2", target=target)
        self.repos.write("WORKFLOW-BACKGROUND.md", BACKGROUNDS.replace("A drop reached", "Once a drop reached"))
        self.assertFails("does not hold its text")

    def test_kept_heading(self):
        self.outcome("aa.step.1.heading.2", outcome="kept", target="WORKFLOW-BACKGROUND.md#1. Start / Where these come from")
        self.assertPasses()
        self.outcome("aa.step.1.heading.2", target="rule.drybench")
        self.assertFails("kept heading is not the heading of its target section")

    def test_kept_clauses_in_a_keyed_rule(self):
        self.outcome("aa.rule.1.2.s1.c1", outcome="kept", target="rule.gauge")
        self.outcome("aa.rule.1.2.s1.c2", outcome="kept", target="rule.gauge")
        self.assertPasses()

    def test_kept_comma_cut_clause(self):
        rows = self.repos.rows("one")
        sentence = "The gauge is read twice; the card is filled in, signed, and filed."
        rows[0]["cuts"] = {"aa.rule.1.2.s1": [sentence.index("signed")]}
        self.repos.save("one", rows)
        pcs = split.load("one", self.repos.root)[0]
        self.repos.write(self.repos.ledger_path("one"), split.write_ledger(split.header("one", rows[0]["cuts"]), pcs))
        self.outcome("aa.rule.1.2.s1.c3", outcome="kept", target="rule.gauge")
        self.assertPasses()

    def test_core_rule_found_twice(self):
        self.repos.write("OTHER.md", '- <a id="rule.drybench"></a>**rule.drybench:** Again.\n')
        self.repos.stage(".")
        self.outcome("aa.rule.1.1.s1", outcome="kept", target="rule.drybench")
        self.assertFails("core rule rule.drybench is found in OTHER.md:1, WORKFLOW.md:5")


class Modes(CheckCase):
    # Check 11.
    def test_staged_and_working_tree(self):
        self.outcome("aa.rule.1.1.s1", outcome="kept", target="rule.drybench")
        self.assertPasses("--staged")
        self.assertPasses()
        self.repos.write("WORKFLOW.md", "# Broken\n")
        self.assertPasses("--staged")
        self.assertFails("core rule rule.drybench is found in no tracked Markdown file")

    def test_target_in_an_ignored_file(self):
        self.repos.write("ignored/core.md", CORE)
        self.outcome("aa.rule.1.1.s1", outcome="reworded", target="ignored/core.md#1. Start", why="w")
        self.assertFails("is not in git's index")
        self.assertFails("is not in git's index", "--staged")

    def test_a_commit(self):
        self.outcome("aa.rule.1.1.s1", outcome="kept", target="rule.drybench")
        self.repos.commit()
        sha = git(self.repos.root, "rev-parse", "HEAD").strip()
        self.assertPasses("--commit", sha)
        self.repos.write("WORKFLOW.md", "# Broken\n")
        self.repos.stage(".")
        self.repos.commit()
        self.assertFails("is found in no tracked Markdown file", "--commit", git(self.repos.root, "rev-parse", "HEAD").strip())



class FromTheBuildReview(CheckCase):
    def test_a_file_the_parser_stops_on_is_one_failure_among_others(self):
        self.repos.write("README.md", "# Readme\n\n```sh\nmake\n")
        self.repos.stage(".")
        self.outcome("aa.rule.1.1.s1", outcome="kept", target="rule.drybench")
        self.outcome("aa.rule.2.1.s1", outcome="dropped")
        out = self.assertFails("README.md: cannot be read as a target: line 3: a code fence that is never closed")
        self.assertIn("aa.rule.2.1.s1 (aa.line.17): dropped with no answer", out)

    def test_a_target_section_with_odd_quotes(self):
        self.repos.write("WORKFLOW-BACKGROUND.md", BACKGROUNDS.replace("Its reading drifted.", 'Its reading drifted 2" a day.'))
        self.outcome("aa.step.1.background.1.s3", outcome="kept", target="WORKFLOW-BACKGROUND.md#1. Start")
        self.assertFails("WORKFLOW-BACKGROUND.md#1. Start: cannot be cut into pieces")

    def test_both_ledgers_deleted(self):
        self.repos.commit()
        for name in ("one", "two"):
            os.remove(os.path.join(self.repos.root, self.repos.ledger_path(name)))
        out = self.assertFails("a ledger in HEAD is gone from the tree")
        self.assertNotIn("nothing to check", out)

    def test_a_commit_that_does_not_exist(self):
        code, out = self.repos.check("--commit", "nosuchsha")
        self.assertEqual(code, 1)
        self.assertIn("nosuchsha is not a commit", out)

    def test_a_heading_path_found_twice(self):
        self.repos.write("WORKFLOW-BACKGROUND.md", BACKGROUNDS + "\n## 1. Start\n\n### Where these come from\n\n- **Again.** x.\n")
        self.outcome("aa.step.1.background.1.s2", outcome="kept", target="WORKFLOW-BACKGROUND.md#1. Start / Where these come from")
        self.assertFails("is found in WORKFLOW-BACKGROUND.md:5, WORKFLOW-BACKGROUND.md:21")

    def test_a_kept_title_targets_the_files_title(self):
        self.repos.write("WORKFLOW.md", CORE.replace("# The core", "# Steps one"))
        self.outcome("aa.step.0.heading.1", outcome="kept", target="WORKFLOW.md#")
        self.assertPasses()

    def test_a_kept_title_must_match_the_files_title(self):
        self.outcome("aa.step.0.heading.1", outcome="kept", target="WORKFLOW.md#")
        self.assertFails("kept heading is not the heading of its target section")

    def test_the_titles_section_is_the_opening_alone(self):
        self.outcome("aa.rule.1.1.s1", outcome="kept", target="WORKFLOW.md#")
        self.assertFails("kept, but WORKFLOW.md# does not hold its text")
        self.repos.write("WORKFLOW.md", CORE.replace("# The core\n", "# The core\n\nThe lid is opened on a dry bench.\n"))
        self.repos.stage(".")
        self.assertPasses()

    def test_an_anchor_written_in_a_paragraph_counts(self):
        self.repos.write("OTHER.md", '<a id="rule.drybench"></a>**rule.drybench:** Again.\n')
        self.repos.write("tools/retention/notes.md", '- <a id="rule.drybench"></a>**rule.drybench:** Not counted.\n')
        self.repos.stage(".")
        self.outcome("aa.rule.1.1.s1", outcome="kept", target="rule.drybench")
        self.assertFails("core rule rule.drybench is found in OTHER.md:1, WORKFLOW.md:5")

    def test_rules_under_tools_retention_are_not_targets(self):
        self.repos.write("tools/retention/notes.md", '- <a id="rule.drybench"></a>**rule.drybench:** Not counted.\n')
        self.repos.stage(".")
        self.outcome("aa.rule.1.1.s1", outcome="kept", target="rule.drybench")
        self.assertPasses()

    def test_the_plugins_copy_of_the_core_is_not_a_target(self):
        self.repos.write("plugin/core/WORKFLOW.md", CORE)
        self.repos.stage(".")
        self.outcome("aa.rule.1.1.s1", outcome="kept", target="rule.drybench")
        self.assertPasses()

    def test_a_rule_found_only_in_the_plugins_copy_is_found_nowhere(self):
        self.repos.write("plugin/core/WORKFLOW.md", CORE.replace("rule.drybench", "rule.onlyplugin"))
        self.repos.stage(".")
        self.outcome("aa.rule.1.1.s1", outcome="kept", target="rule.onlyplugin")
        self.assertFails("core rule rule.onlyplugin is found in no tracked Markdown file")

    def test_an_entry_missing_a_field(self):
        rows = self.repos.rows("one")
        del rows[3]["kinds"]
        self.repos.save("one", rows)
        self.assertFails(f"{rows[3]['id']}: an entry without kinds")

    def test_every_step_runs_after_a_failure(self):
        self.repos.set("aa.rule.1.1.s1", hash="0" * 16)
        self.outcome("aa.rule.2.1.s1", outcome="dropped")
        out = self.assertFails("in the ledger")
        self.assertIn("dropped with no answer", out)

    def test_a_kept_heading_as_text_inside_a_section(self):
        self.outcome("aa.step.1.heading.2", outcome="kept", target="WORKFLOW-BACKGROUND.md#1. Start")
        self.assertFails("kept heading is not the heading of its target section")

    def test_a_section_ends_at_the_next_heading_of_its_level(self):
        self.outcome("aa.step.1.background.1.s3", outcome="kept", target="WORKFLOW-BACKGROUND.md#1. Start / Notes")
        self.assertPasses()
        self.outcome("aa.step.1.background.1.s3", target="WORKFLOW-BACKGROUND.md#1. Start / Where these come from")
        self.assertFails("does not hold its text")
        self.outcome("aa.step.1.background.1.s3", target="WORKFLOW-BACKGROUND.md#1. Start")
        self.assertPasses()

    def test_a_commit_is_compared_with_its_first_parent(self):
        self.repos.commit()
        root = git(self.repos.root, "rev-parse", "HEAD").strip()
        self.outcome("aa.rule.1.1.s1", outcome="kept", target="rule.drybench")
        self.repos.commit()
        self.outcome("aa.rule.1.1.s1", outcome="pending", target=None)
        self.repos.commit()
        back = git(self.repos.root, "rev-parse", "HEAD").strip()
        self.outcome("aa.rule.2.1.s1", outcome="dropped", answer="a", why="w")
        self.repos.commit()
        self.assertFails("set back to pending from kept", "--commit", back)
        self.assertPasses("--commit", root)
        self.repos.write("WORKFLOW.md", "# Broken\n")
        self.repos.stage(".")
        self.assertPasses("--commit", git(self.repos.root, "rev-parse", "HEAD").strip())
        self.repos.write("WORKFLOW.md", CORE)
        self.outcome("aa.rule.1.1.s1", outcome="kept", target="rule.drybench")
        self.repos.commit()
        git(self.repos.root, "rm", "-q", "--cached", "WORKFLOW.md")
        self.assertPasses("--commit", git(self.repos.root, "rev-parse", "HEAD").strip())

    def test_cross_source_merges_by_text_and_step(self):
        self.outcome("aa.step.1.heading.2", outcome="kept", target="WORKFLOW-BACKGROUND.md#1. Start / Where these come from")
        self.outcome("aa.step.2.heading.2", outcome="kept", target="WORKFLOW-BACKGROUND.md#2. Measure / Where these come from")
        self.outcome("aa.step.1.heading.1", outcome="kept", target="WORKFLOW-BACKGROUND.md#1. Start")
        for target in ("aa.step.2.heading.2", "aa.step.1.heading.1"):
            with self.subTest(target=target):
                self.outcome("bb.step.1.heading.2", outcome="merged", target=target)
                self.assertFails("not the same text or the same rule")

    def test_merges_by_the_numbers_of_a_background_title(self):
        self.outcome("bb.rule.1.2.s1", outcome="kept", target="rule.gauge")
        self.repos.write("WORKFLOW.md", CORE.replace("signed, and filed.", "signed, and filed. The card is kept."))
        self.repos.stage(".")
        self.outcome("aa.step.1.background.2.s2", outcome="merged", target="bb.rule.1.2.s1", why="w")
        self.assertPasses()
        self.outcome("aa.step.1.background.1.s2", outcome="merged", target="bb.rule.1.2.s1", why="w")
        self.assertFails("not the same text or the same rule")

    def test_comma_cut_clauses_need_commas_on_both_sides(self):
        sentence = "The gauge is read twice; the card is filled in, signed, and filed."
        rows = self.repos.rows("one")
        cuts = {"aa.rule.1.2.s1": [sentence.index("signed")]}
        pcs = split.load("one", self.repos.root, cuts)[0]
        self.repos.write(self.repos.ledger_path("one"), split.write_ledger(split.header("one", cuts), pcs))
        self.outcome("aa.rule.1.2.s1.c3", outcome="kept", target="rule.gauge")
        self.outcome("aa.rule.1.2.s1.c1", outcome="kept", target="rule.gauge")
        self.outcome("aa.rule.1.2.s1.c2", outcome="kept", target="rule.gauge")
        self.assertPasses()
        for changed in ("The gauge is read twice; the card is filled in and signed, and filed.",
                        "The gauge is read twice; the card is filled in, signed, and filed today.",
                        "The gauge is read twice; the card is filled in today, signed, and filed.",
                        "First, The gauge is read twice; the card is filled in, signed, and filed."):
            with self.subTest(changed=changed):
                self.repos.write("WORKFLOW.md", CORE.replace(sentence, changed))
                self.assertFails("rule.gauge does not hold its text")
        for key in ("aa.rule.1.2.s1.c1", "aa.rule.1.2.s1.c2"):
            self.outcome(key, outcome="pending", target=None)
        self.repos.write("WORKFLOW.md", CORE.replace(sentence, "The gauge is read twice; the card is filled in and signed, and filed."))
        self.assertFails("aa.rule.1.2.s1.c3 (aa.line.6): kept, but rule.gauge does not hold its text")

    def test_a_sentence_with_a_semicolon_kept_across_kinds(self):
        self.outcome("aa.rule.1.2.s1.c2", outcome="kept", target="WORKFLOW.md#1. Start")
        self.repos.write("WORKFLOW.md", CORE + "\n## 3. Notes\n\nThe gauge is read twice; the card is filled in, signed, and filed.\n")
        self.outcome("aa.rule.1.2.s1.c2", target="WORKFLOW.md#3. Notes")
        self.assertPasses()

    def test_settings_and_adapters_only_from_their_section(self):
        self.outcome("aa.rule.1.1.s1", outcome="made general", target="rule.drybench", why="w", detail="setting.benchmat")
        self.assertPasses()
        self.repos.write("WORKFLOW.md", CORE.replace("## Settings and adapters", "## Other"))
        self.assertFails("detail setting.benchmat is not in")

    def test_made_general_and_converted_need_their_target_and_why(self):
        for fields, words in ((dict(outcome="made general", target="rule.nothing", why="w", detail="setting.benchmat"),
                               "core rule rule.nothing is found in no"),
                              (dict(outcome="converted", target="rule.drybench"), "converted with no why")):
            with self.subTest(fields=fields):
                self.repos.new_ledgers()
                self.outcome("aa.rule.1.1.s1", **fields)
                self.assertFails(words)

    def test_a_draft_rule_must_be_a_local_rule(self):
        self.outcome("aa.step.1.background.2.s2", outcome="held for a project", target="drafts/one/WORKFLOW.md#rule.bench")
        self.assertFails("draft rule drafts/one/WORKFLOW.md#rule.bench does not exist")


class TheGuardOf3n(CheckCase):
    """#3's 3n: what the step commits' reviews found no check for."""

    def test_a_draft_names_every_setting_and_adapter(self):
        self.assertPasses()
        lever = "- Lever ([setting.lever](../../WORKFLOW.md#setting.lever)): the left one.\n"
        cases = [
            ("removed", DRAFT.replace(lever, "")),
            ("under another heading", DRAFT.replace(lever, "").replace("## 1. Start\n", "## 1. Start\n\n" + lever)),
            ("named without a link", DRAFT.replace(lever, "- Lever (`setting.lever`): the left one.\n")),
            ("a link to a longer key", DRAFT.replace(lever, lever.replace("setting.lever", "setting.leverx"))),
        ]
        for name, text in cases:
            with self.subTest(name):
                self.repos.write("drafts/one/WORKFLOW.md", text)
                self.repos.stage(".")
                self.assertFails('drafts/one/WORKFLOW.md: its "Settings" names no line for setting.lever')
        self.repos.write("drafts/one/WORKFLOW.md", DRAFT.replace("## Settings\n", "## Values\n"))
        self.repos.stage(".")
        out = self.assertFails('drafts/one/WORKFLOW.md: has no "Settings" section')
        self.assertNotIn("names no line", out)

    def test_a_cross_source_merge_of_other_text_needs_a_why(self):
        self.outcome("bb.rule.1.2.s1", outcome="kept", target="rule.other")
        self.repos.write("WORKFLOW.md", CORE.replace("Something else entirely.", "The card is kept."))
        self.repos.stage(".")
        self.outcome("aa.rule.1.2.s1.c1", outcome="merged", target="bb.rule.1.2.s1")
        self.assertFails("of the other source, whose text differs, with no why")
        self.outcome("aa.rule.1.2.s1.c1", outcome="merged", target="bb.rule.1.2.s1", why="the same, said shorter")
        self.assertPasses()

    def test_a_draft_rule_is_its_own_sources(self):
        self.outcome("bb.step.1.background.1.s2", outcome="held for a project",
                     target="drafts/one/WORKFLOW.md#localrule.1.bench")
        self.assertFails("is not in drafts/two/WORKFLOW.md, its own source's draft")
        self.repos.new_ledgers()
        self.outcome("bb.rule.1.2.s1", outcome="made general", target="rule.gauge", why="w",
                     detail="drafts/one/WORKFLOW.md#localrule.1.bench")
        self.assertFails("is not in drafts/two/WORKFLOW.md, its own source's draft")

    def test_a_held_piece_left_in_a_core_rule(self):
        self.outcome("aa.rule.1.1.s1", outcome="held for a project", target="drafts/one/WORKFLOW.md#localrule.1.bench")
        self.assertFails("held for a project, but core rule rule.drybench still holds its text")
        self.repos.write("WORKFLOW.md", CORE.replace("The lid is opened on a dry bench.", "The lid is opened.").replace(
            "\n## Settings and adapters", "\n### Where these come from\n\n- **Bench.** The lid is opened on a dry bench.\n"
            "\n## Settings and adapters"))
        self.repos.stage(".")
        self.assertPasses()


class KindsCountsReadingsRelease(CheckCase):
    QUOTED = "aa.step.2.background.1.s2"

    def assertPasses(self, *argv):
        """A release needs docs/sources.md (3n): a run meant to pass writes it first."""
        if "--release" in argv:
            self.repos.map()
        super().assertPasses(*argv)

    def all_read(self):
        """Every piece dropped with an answer, every quote marked, all staged and read."""
        for name in ("one", "two"):
            rows = self.repos.rows(name)
            for r in rows[1:]:
                r.update(outcome="dropped", answer="#2, round 1", why="w", kinds=["term"] * len(r["kinds"]))
            self.repos.save(name, rows)
        self.repos.stage(".")
        keys = [r["id"] for n in ("one", "two") for r in self.repos.rows(n)[1:]]
        code, out = self.repos.check("--read", *keys)
        self.assertEqual(code, 0, out)
        self.repos.stage(".")

    # Check 12.
    def test_an_owner_kind_changed(self):
        self.outcome(self.QUOTED, kinds=["owner"])
        self.repos.commit()
        self.outcome(self.QUOTED, kinds=["term"])
        self.assertFails(f"{self.QUOTED} (aa.line.23): quote 1 changed from owner to term with no answer")
        self.outcome(self.QUOTED, answer="#2, comment 3")
        code, out = self.repos.check()
        self.assertEqual(code, 0, out)
        self.assertIn(f"listed: {self.QUOTED} (aa.line.23): quote 1 changed from owner to term", out)

    def test_other_kind_changes_are_listed(self):
        self.outcome(self.QUOTED, kinds=["term"])
        self.repos.commit()
        self.outcome(self.QUOTED, kinds=["label"])
        code, out = self.repos.check()
        self.assertEqual(code, 0, out)
        self.assertIn("quote 1 changed from term to label", out)

    # Check 13.
    def test_one_text_kept_twice(self):
        target = "WORKFLOW-BACKGROUND.md#1. Start / Where these come from"
        self.repos.write("WORKFLOW-BACKGROUND.md", BACKGROUNDS.replace("- **The bench.**", "*Backs 1.1.*\n\n- **The bench.**"))
        self.outcome("aa.step.1.paragraph.1.s1", outcome="kept", target=target)
        self.outcome("aa.step.2.paragraph.1.s1", outcome="kept", target=target)
        self.assertFails("one of 2 kept pieces of one text, which " + target + " holds 1 times")
        self.repos.write("WORKFLOW-BACKGROUND.md", BACKGROUNDS.replace("- **The bench.**", "*Backs 1.1.*\n\n*Backs 1.1.*\n\n- **The bench.**"))
        self.assertPasses()

    # Check 14.
    def test_a_reading_goes_stale_with_its_target_or_its_why(self):
        self.all_read()
        self.assertPasses("--staged", "--release")
        self.outcome("aa.rule.1.1.s1", outcome="reworded", target="rule.drybench", why="w", answer=None)
        self.assertFails("aa.rule.1.1.s1 (aa.line.5): not read against its target", "--staged", "--release")
        self.assertEqual(self.repos.check("--read", "aa.rule.1.1.s1")[0], 0)
        self.repos.stage(".")
        self.assertPasses("--staged", "--release")
        self.repos.write("WORKFLOW.md", CORE.replace("on a dry bench.", "on a dry, clean bench."))
        self.repos.stage(".")
        self.assertFails("aa.rule.1.1.s1 (aa.line.5): not read", "--staged", "--release")
        self.repos.write("WORKFLOW.md", CORE)
        self.repos.stage(".")
        self.assertPasses("--staged", "--release")
        self.outcome("aa.rule.1.1.s1", why="w, said again")
        self.assertFails("not read", "--staged", "--release")
        self.repos.commit()
        self.outcome("aa.step.1.heading.1", answer="#2, round 2")
        self.assertFails("aa.rule.1.1.s1 (aa.line.5): not read", "--staged", "--release")

    def test_a_pointer_added_to_a_rule_keeps_its_reading(self):
        # #27: a rule's closing pointer to its backgrounds is layout, as a rule's number is in a source.
        self.all_read()
        self.outcome("aa.rule.1.1.s1", outcome="reworded", target="rule.drybench", why="w", answer=None)
        self.assertEqual(self.repos.check("--read", "aa.rule.1.1.s1")[0], 0)
        self.repos.stage(".")
        self.assertPasses("--staged", "--release")
        pointer = " Background: [step 1](WORKFLOW-BACKGROUND.md#background.start), [step A](WORKFLOW-BACKGROUND.md#background.agents)."
        self.repos.write("WORKFLOW.md", CORE.replace("on a dry bench.", "on a dry bench." + pointer)
                                            .replace("signed, and filed.", "signed, and filed." + pointer))
        self.repos.stage(".")
        self.assertPasses("--staged", "--release")
        self.repos.write("WORKFLOW.md", CORE.replace("on a dry bench.", "on a dry, clean bench." + pointer))
        self.repos.stage(".")
        self.assertFails("aa.rule.1.1.s1 (aa.line.5): not read", "--staged", "--release")

    def test_a_rules_pointer_is_read_as_layout_in_either_form(self):
        # #27: a step's pointer, a local workflow's "the loop" pointer, and several, are cut from a target's rule.
        import split
        for tail in (" Background: [step 2](WORKFLOW-BACKGROUND.md#background.writeplan).",
                     " Background: [the loop](WORKFLOW-BACKGROUND.md#background.loop).",
                     " Background: [the loop](WORKFLOW-BACKGROUND.md#background.loop), [step A](WORKFLOW-BACKGROUND.md#background.agents)."):
            with self.subTest(tail=tail):
                text = '- <a id="localrule.1.mat"></a>**localrule.1.mat:** A felt mat.' + tail + "\n"
                self.assertEqual([b.text for b in split.parse(text, target=True)], ["A felt mat."])

    def test_a_reading_typed_by_hand(self):
        self.all_read()
        self.outcome("aa.rule.1.1.s1", read="0" * 16)
        self.assertFails("aa.rule.1.1.s1 (aa.line.5): not read", "--staged", "--release")

    def test_read_refuses_unknown_failing_or_unstaged(self):
        self.assertEqual(self.repos.check("--read", "aa.rule.9.9.s1")[0], 1)
        self.outcome("aa.rule.1.1.s1", outcome="dropped")
        code, out = self.repos.check("--read", "aa.rule.1.1.s1")
        self.assertEqual(code, 1)
        self.assertIn("not read, as unknown or failing: aa.rule.1.1.s1", out)
        self.outcome("aa.rule.1.1.s1", answer="a", why="w")
        self.repos.set("aa.rule.2.1.s1", why="unstaged")
        code, out = self.repos.check("--read", "aa.rule.1.1.s1")
        self.assertEqual(code, 1)
        self.assertIn("has unstaged changes", out)

    # Check 15.
    def test_release_fails_on_pending_unmarked_and_unread(self):
        self.all_read()
        self.assertPasses("--staged", "--release")
        cases = [
            (dict(outcome="pending", answer=None), "pending at the release"),
            (dict(kinds=["unmarked"]), "a quote unmarked at the release"),
            (dict(outcome="converted", target="rule.drybench", why="w", answer=None), "not read against its target"),
        ]
        for fields, words in cases:
            with self.subTest(words=words):
                rows = {n: self.repos.rows(n) for n in ("one", "two")}
                try:
                    self.outcome(self.QUOTED, **fields)
                    self.assertFails(f"{self.QUOTED} (aa.line.23): {words}", "--staged", "--release")
                finally:
                    for n, r in rows.items():
                        self.repos.save(n, r)
                    self.repos.stage(".")

    def test_an_owner_kind_changed_on_an_old_answer(self):
        self.outcome(self.QUOTED, outcome="dropped", answer="#2, round 1", why="w", kinds=["owner"])
        self.repos.commit()
        self.outcome(self.QUOTED, kinds=["term"])
        self.assertFails("quote 1 changed from owner to term with no answer")
        self.outcome(self.QUOTED, answer="#2, round 1; the quote is a term: #2, comment 4")
        self.assertPasses()

    def test_release_with_one_ledger_never_added(self):
        self.all_read()
        os.remove(os.path.join(self.repos.root, self.repos.ledger_path("two")))
        self.repos.stage(".")
        self.assertFails(f"{self.repos.ledger_path('two')}: no ledger at the release", "--staged", "--release")

    def test_every_field_of_a_reading(self):
        self.all_read()
        key = self.QUOTED
        self.outcome(key, outcome="made general", target="rule.drybench", why="w", detail="setting.benchmat", answer=None)
        self.assertEqual(self.repos.check("--read", key)[0], 0)
        self.repos.stage(".")
        self.assertPasses("--staged", "--release")
        # Each change leaves the target text as it was, so only the field itself can make the reading stale.
        same = CORE.replace("Something else entirely.", "The lid is opened on a dry bench.").replace(
            "which lever opens the lid.", "what the bench stands on.")
        self.repos.write("WORKFLOW.md", same)
        self.repos.stage(".")
        self.assertEqual(self.repos.check("--read", key)[0], 0)
        self.repos.stage(".")
        self.assertPasses("--staged", "--release")
        changes = {
            "target": dict(target="rule.other"),
            "detail": dict(detail="setting.lever"),
            "kinds": dict(kinds=["label"]),
            "why": dict(why="w2"),
            "answer": dict(answer="a"),
        }
        for field, fields in changes.items():
            with self.subTest(field=field):
                rows = {n: self.repos.rows(n) for n in ("one", "two")}
                try:
                    self.outcome(key, **fields)
                    self.assertFails(f"{key} (aa.line.23): not read", "--staged", "--release")
                finally:
                    for n, r in rows.items():
                        self.repos.save(n, r)
                    self.repos.stage(".")
        self.repos.write("WORKFLOW.md", same.replace("what the bench stands on.", "what the bench stands on, and why.", 1))
        self.repos.stage(".")
        self.assertFails(f"{key} (aa.line.23): not read", "--staged", "--release")

    def test_the_outcome_of_a_reading(self):
        self.all_read()
        key = self.QUOTED
        self.outcome(key, outcome="reworded", target="rule.drybench", why="w", answer=None)
        self.assertEqual(self.repos.check("--read", key)[0], 0)
        self.repos.stage(".")
        self.assertPasses("--staged", "--release")
        self.outcome(key, outcome="converted")
        self.assertFails(f"{key} (aa.line.23): not read", "--staged", "--release")

    def test_held_and_merged_readings_follow_their_targets(self):
        self.all_read()
        held, kept, merged = "aa.step.1.background.2.s2", "aa.rule.1.1.s1", "bb.rule.1.1.s1"
        self.outcome(held, outcome="held for a project", target="drafts/one/WORKFLOW.md#localrule.1.bench", answer=None)
        self.outcome(kept, outcome="kept", target="rule.drybench", answer=None)
        self.outcome(merged, outcome="merged", target=kept, answer=None)
        self.assertEqual(self.repos.check("--read", held, merged)[0], 0)
        self.repos.stage(".")
        self.assertPasses("--staged", "--release")
        self.repos.write("drafts/one/WORKFLOW.md", DRAFT.replace("gave both.**", "gave both.**").replace(
            "**localrule.1.bench:** One afternoon gave both.", "**localrule.1.bench:** One afternoon gave both, and more."))
        self.outcome(kept, outcome="reworded", why="w")
        out = self.assertFails(f"{held} (aa.line.13): not read", "--staged", "--release")
        self.assertIn(f"{merged} (bb.line.5): not read", out)

    def test_read_writes_only_the_named_entries_in_the_ledger_format(self):
        self.outcome("aa.rule.1.1.s1", outcome="dropped", answer="a", why="w")
        self.assertEqual(self.repos.check("--read", "aa.rule.1.1.s1")[0], 0)
        rows = self.repos.rows("one")
        self.assertEqual([r["id"] for r in rows[1:] if r["read"]], ["aa.rule.1.1.s1"])
        with open(os.path.join(self.repos.root, self.repos.ledger_path("one")), encoding="utf-8") as f:
            text = f.read()
        self.assertTrue(text.splitlines()[0].startswith('{"source":"one","file":'), text.splitlines()[0])
        line = next(x for x in text.splitlines() if '"aa.rule.1.1.s1"' in x)
        self.assertTrue(line.startswith('{"id":"aa.rule.1.1.s1","hash":'), line)

    def test_read_refuses_entries_without_fields(self):
        rows = self.repos.rows("one")
        del rows[3]["why"]
        self.repos.save("one", rows)
        self.repos.stage(".")
        code, out = self.repos.check("--read", rows[4]["id"])
        self.assertEqual(code, 1)
        self.assertIn("entries without fields", out)

    def test_one_heading_kept_twice(self):
        target = "WORKFLOW-BACKGROUND.md#1. Start / Where these come from"
        self.outcome("aa.step.1.heading.2", outcome="kept", target=target)
        self.outcome("aa.step.2.heading.2", outcome="kept", target=target)
        self.assertFails("one of 2 kept pieces of one text")

    def test_release_without_ledgers(self):
        for name in ("one", "two"):
            os.remove(os.path.join(self.repos.root, self.repos.ledger_path(name)))
        self.repos.stage(".")
        self.assertFails("--release: no ledger, so no piece is accounted for", "--staged", "--release")

    def test_kept_and_unflagged_needs_no_reading(self):
        self.all_read()
        self.outcome("aa.rule.1.1.s1", outcome="kept", target="rule.drybench", answer=None)
        self.assertPasses("--staged", "--release")
        self.outcome("aa.rule.2.1.s1", outcome="kept", target="rule.other", answer=None)
        self.repos.write("WORKFLOW.md", CORE.replace("Something else entirely.", "The reading is written down."))
        self.repos.stage(".")
        self.assertPasses("--staged", "--release")
        self.outcome("aa.step.1.background.1.s1", outcome="kept", target="WORKFLOW-BACKGROUND.md#1. Start", answer=None)
        self.repos.write("WORKFLOW-BACKGROUND.md", BACKGROUNDS.replace("- **The bench.**", "- **1.1 The bench.**"))
        self.repos.stage(".")
        self.assertFails("aa.step.1.background.1.s1 (aa.line.12): not read", "--staged", "--release")

    def test_a_kept_piece_is_read_against_its_own_block(self):
        self.all_read()
        self.repos.write("WORKFLOW-BACKGROUND.md", BACKGROUNDS.replace("- **The bench.**", "- **1.1 The bench.**"))
        self.outcome("aa.step.1.background.1.s1", outcome="kept", target="WORKFLOW-BACKGROUND.md#1. Start", answer=None)
        self.assertEqual(self.repos.check("--read", "aa.step.1.background.1.s1")[0], 0)
        self.repos.stage(".")
        self.assertPasses("--staged", "--release")
        changed = BACKGROUNDS.replace("- **The bench.**", "- **1.1 The bench.**").replace("Its reading drifted.", "Its reading drifted, once.")
        self.repos.write("WORKFLOW-BACKGROUND.md", changed)
        self.repos.stage(".")
        self.assertPasses("--staged", "--release")
        self.repos.write("WORKFLOW-BACKGROUND.md", changed.replace("A drop reached the gauge once.", "A drop reached the gauge once, at noon."))
        self.repos.stage(".")
        self.assertFails("aa.step.1.background.1.s1 (aa.line.12): not read", "--staged", "--release")


if __name__ == "__main__":
    unittest.main()


class ChangedUpstream(CheckCase):
    """33a (#33): a ledger carried to a new pin keeps the lines its source no longer holds, as changed upstream."""

    all_read = KindsCountsReadingsRelease.all_read

    def assertPasses(self, *argv):
        if "--release" in argv:
            self.repos.map()
        CheckCase.assertPasses(self, *argv)

    def upstream(self, **fields):
        """A line changed upstream added to source one's ledger, from a pin before the ledger's."""
        rows = self.repos.rows("one")
        row = dict.fromkeys(split.FIELDS)
        row.update(id="aa.rule.1.9.s1@0ld", hash="0123456789abcdef", kinds=[], outcome=split.UPSTREAM,
                   target="rule.drybench", why="the source reworded it", was={"pin": "0ld", "outcome": "reworded"})
        row.update(fields)
        rows.append({k: v for k, v in row.items() if v is not None or k in split.FIELDS})
        self.repos.save("one", rows)
        self.repos.stage(".")
        return row["id"]

    def test_a_line_changed_upstream_passes_and_is_listed_in_the_mapping(self):
        self.upstream()
        self.assertPasses()
        self.repos.map()
        with open(os.path.join(self.repos.root, split.MAPPING), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("## Changed upstream", text)
        self.assertIn("| `aa.rule.1.9.s1@0ld` | `0ld` | reworded | rule.drybench |", text)

    def test_what_a_line_changed_upstream_needs(self):
        pin = self.repos.rows("one")[0]["pin"]
        for fields, words in ((dict(was=None), "changed upstream with no `was` naming the pin"),
                              (dict(id=f"aa.rule.1.9.s1@{pin}", was={"pin": pin, "outcome": "kept"}), "its pin is the ledger's own"),
                              (dict(was={"pin": "0ld", "outcome": "pending"}), "which held no decision"),
                              (dict(target="rule.nowhere"), "rule.nowhere")):
            with self.subTest(fields=fields):
                self.repos.new_ledgers()
                self.repos.stage(".")
                self.upstream(**fields)
                self.assertFails(words)

    def test_a_piece_merged_into_a_line_changed_upstream(self):
        key = self.upstream()
        self.outcome("bb.rule.1.1.s1", outcome="merged", target=key)
        self.assertPasses()
        self.repos.new_ledgers()
        self.repos.stage(".")
        key = self.upstream(was={"pin": "0ld", "outcome": "dropped"}, answer="#2", target=None)
        self.outcome("bb.rule.1.1.s1", outcome="merged", target=key)
        self.assertFails(f"merged into {key}, changed upstream from no final outcome")

    def test_the_release_asks_its_reading(self):
        self.all_read()
        key = self.upstream()
        self.assertFails(f"{key}: changed upstream and not read against the source's new wording", "--staged", "--release")
        self.assertEqual(self.repos.check("--read", key)[0], 0)
        self.repos.stage(".")
        self.assertPasses("--staged", "--release")
