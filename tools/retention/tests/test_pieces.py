"""0c: sentences, clauses, keys, hashes, flags and quotes; the ledger (#2's plan, "Checks" of 0c)."""

import io
import json
import os
import subprocess
import tempfile
import unittest
from unittest import mock

import split

HERE = os.path.dirname(__file__)


def fixture(name):
    with open(os.path.join(HERE, "fixtures", name), encoding="utf-8") as f:
        return f.read()


def cut(text, kind="paragraph"):
    """The pieces' texts of one block written as `text`."""
    prefix = {"paragraph": "", "rule": "## 1. One\n\n- **1.1** ", "background": "- "}[kind]
    return [p.text for p in split.pieces("fx", split.parse(prefix + text + "\n")) if ".heading." not in p.key]


def by_key(text=None):
    return {p.key: p for p in split.pieces("fx", split.parse(text or fixture("pieces.md")))}


class Italics(unittest.TestCase):
    # Check 6.
    def test_backs_line_is_one_piece_and_a_note_of_three_gives_three(self):
        self.assertEqual(cut("*Backs 9.9.*"), ["*Backs 9.9.*"])
        self.assertEqual(cut("*Backs 1.1. Backs 1.2. Backs both.*"), ["*Backs 1.1.", "Backs 1.2.", "Backs both.*"])


class Quotes(unittest.TestCase):
    # Check 7.
    def test_quote_of_three_sentences_stays_whole(self):
        self.assertEqual(cut('The helper said "Lift it. Then wait. Then read." and left.'),
                         ['The helper said "Lift it. Then wait. Then read." and left.'])

    def test_question_in_quotes_then_capital_is_cut_after_the_mark(self):
        self.assertEqual(cut('Asked "was it done?" The answer came later.'),
                         ['Asked "was it done?"', "The answer came later."])

    def test_question_in_quotes_then_lower_case_date_or_ellipsis_cuts_nothing(self):
        self.assertEqual(cut('Asked "is it dry?" the helper nodded.'), ['Asked "is it dry?" the helper nodded.'])
        self.assertEqual(cut('A quote ends: "keep it dry." (2026-01-02). Next it rained.'),
                         ['A quote ends: "keep it dry." (2026-01-02).', "Next it rained."])
        self.assertEqual(cut('A note "first part" ... "second part" stays whole.'),
                         ['A note "first part" ... "second part" stays whole.'])

    def test_exclamation_and_bracket_closers(self):
        self.assertEqual(cut("Stop it! Then wait."), ["Stop it!", "Then wait."])
        self.assertEqual(cut("It ends here (in brackets.) Then more."), ["It ends here (in brackets.)", "Then more."])

    def test_odd_quote_marks_stop(self):
        with self.assertRaises(split.SplitError):
            cut('A quote "never closed. Then more.')


class NumbersAndCode(unittest.TestCase):
    # Check 8.
    def test_numbers_and_code_cut_nothing(self):
        self.assertEqual(cut("A reading of 7.6 s, version 0.59.3 and rule 2.18 in a sentence cut nothing."),
                         ["A reading of 7.6 s, version 0.59.3 and rule 2.18 in a sentence cut nothing."])
        self.assertEqual(cut("The command `run. now` and `stop.` with text between them cut nothing."),
                         ["The command `run. now` and `stop.` with text between them cut nothing."])


class SentenceStarts(unittest.TestCase):
    # Check 9.
    def test_cut_before_backtick_hash_name_and_gate(self):
        self.assertEqual(cut("Next it rained. `measure` starts a sentence. #12 starts one too."),
                         ["Next it rained.", "`measure` starts a sentence.", "#12 starts one too."])
        self.assertEqual(cut("**1.4 A name.** v2's check came first.", "background"),
                         ["**1.4 A name.**", "v2's check came first."])
        loop = [p.text for k, p in by_key().items() if k.startswith("fx.loop.1.")]
        self.assertEqual(loop, ["**Start** - open the tool.", "*Gate:* the bench is dry."])


class Bold(unittest.TestCase):
    # Check 10.
    def test_bold_title_and_bold_span_of_two(self):
        self.assertEqual(cut("**1.1 The lever.** The helper left.", "background"), ["**1.1 The lever.**", "The helper left."])
        source = "**No lever without a mat. This is a rule of the bench.** Both came at once."
        parts = cut(source, "background")
        self.assertEqual(parts, ["**No lever without a mat.", "This is a rule of the bench.**", "Both came at once."])
        self.assertEqual(" ".join(parts), source)


class Clauses(unittest.TestCase):
    # Check 11.
    def test_rule_sentence_cut_at_semicolons_and_marked_commas(self):
        rule = "The lid is opened with the lever; the gauge is read twice; the card is filled in, signed, and filed."
        self.assertEqual(cut(rule, "rule"), ["The lid is opened with the lever;", "the gauge is read twice;",
                                             "the card is filled in, signed, and filed."])
        at = rule.index("signed")
        pcs = split.pieces("fx", split.parse("## 1. One\n\n- **1.1** " + rule + "\n"), {"fx.rule.1.1.s1": [at]})
        self.assertEqual([p.key for p in pcs][1:], ["fx.rule.1.1.s1.c1", "fx.rule.1.1.s1.c2",
                                                    "fx.rule.1.1.s1.c3", "fx.rule.1.1.s1.c4"])
        self.assertEqual(pcs[-1].text, "signed, and filed.")

    def test_semicolons_in_code_or_quotes_cut_nothing(self):
        self.assertEqual(cut('Run `a; b` and say "c; d" then stop.', "rule"), ['Run `a; b` and say "c; d" then stop.'])

    def test_comma_cuts_that_stop(self):
        text = '## 1. One\n\n- **1.1** A b, c d, `e, f` and "g, h" end.\n\n### Where\n\n- One, two.\n'
        blocks = split.parse(text)
        rule = "A b, c d, `e, f` and \"g, h\" end."
        self.assertEqual(split.comma_offsets(rule), [5, 10])
        for cuts in ({"fx.rule.1.1.s1": [3]}, {"fx.rule.1.1.s1": [rule.index("f`")]},
                     {"fx.rule.1.1.s1": [rule.index("h\"")]}, {"fx.rule.9.9.s1": [5]},
                     {"fx.step.1.background.1.s1": [5]}):
            with self.subTest(cuts=cuts), self.assertRaises(split.SplitError):
                split.pieces("fx", blocks, cuts)

    def test_background_sentence_is_not_cut_at_semicolons(self):
        self.assertEqual(cut("**1.4 A name.** v2's check came first; it is a background.", "background"),
                         ["**1.4 A name.**", "v2's check came first; it is a background."])


class Keys(unittest.TestCase):
    # Check 12.
    def test_same_sentence_under_two_steps_two_keys_one_hash(self):
        pcs = by_key()
        one, two = pcs["fx.step.1.paragraph.1.s1"], pcs["fx.step.2.paragraph.1.s1"]
        self.assertEqual((one.text, one.hash), (two.text, two.hash))

    def test_heading_key_has_no_sentence_part(self):
        self.assertEqual(by_key()["fx.step.1.heading.1"].text, "1. Start")

    def test_hash_ignores_wrapping(self):
        self.assertEqual(split.text_hash("a  b\n c"), split.text_hash("a b c"))
        self.assertEqual(len(split.text_hash("a")), 16)

    def test_line_of_a_sentence_on_a_wrapped_line(self):
        pcs = split.pieces("fx", split.parse("- One sentence\n  here. Two\n  three.\n"))
        self.assertEqual([p.line for p in pcs], [1, 2])


class Flags(unittest.TestCase):
    # Check 13.
    def test_ref_words_rule_numbers_and_bare_issues(self):
        for text in ("It says so here.", "Here it is.", "Step 2 says so.", "As above.", "See below.", "In this file.", "In this repository.",
                     "As step 2 does.", "Rule 2.18 again.", "Rule A.4 again.", "Fixed in #12."):
            with self.subTest(text=text):
                self.assertEqual(split._piece("k", text, split.parse(text)[0], 0).flags, ["ref"])
        for text in ("Where it went.", "There it is.", "Fixed in owner/repo#12."):
            with self.subTest(text=text):
                self.assertEqual(split._piece("k", text, split.parse(text)[0], 0).flags, [])

    def test_quotes_counted_with_their_words(self):
        self.assertEqual(by_key()["fx.step.1.background.1.s2"].quotes, [6])
        self.assertEqual(split._piece("k", 'Run `say "x"` and "two words" now.', split.parse("x")[0], 0).quotes, [2])


class Ledger(unittest.TestCase):
    # Check 14: write a ledger, compare it, show a piece, a kinds count that differs.
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = self.root = self.tmp.name
        clone = os.path.join(root, "clone")
        os.makedirs(clone)
        with open(os.path.join(clone, "WORKFLOW.md"), "w", encoding="utf-8") as f:
            f.write(fixture("pieces.md"))
        git = ["git", "-C", clone, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "core.hooksPath=/dev/null"]
        env = split.clean_env()
        for args in (["init", "-q"], ["add", "WORKFLOW.md"], ["commit", "-q", "-m", "fixture"]):
            subprocess.run(git + args, check=True, env=env, timeout=60)
        pin = subprocess.run(git + ["rev-parse", "HEAD"], check=True, env=env, capture_output=True, text=True).stdout.strip()
        os.makedirs(os.path.join(root, ".reverse-ponytail"))
        with open(os.path.join(root, split.SETTINGS), "w", encoding="utf-8") as f:
            json.dump({"sources": {"fixture": clone}}, f)
        self.patch = mock.patch.dict(split.SOURCES, {"fixture": {"key": "fx", "file": "WORKFLOW.md", "pin": pin}}, clear=True)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def run_main(self, *argv):
        out = io.StringIO()
        return split.main(list(argv), root=self.root, out=out), out.getvalue()

    def ledger(self):
        with open(os.path.join(self.root, split.LEDGER_DIR, "fixture.jsonl"), encoding="utf-8") as f:
            return [json.loads(line) for line in f.read().splitlines()]

    def save(self, rows):
        with open(os.path.join(self.root, split.LEDGER_DIR, "fixture.jsonl"), "w", encoding="utf-8") as f:
            f.write("\n".join(json.dumps(r, separators=(",", ":")) for r in rows) + "\n")

    def test_write_then_compare_finds_nothing(self):
        self.assertEqual(self.run_main("write", "fixture")[0], 0)
        self.assertEqual(self.run_main("compare", "fixture"), (0, ""))

    def test_the_ledger_lines_as_written(self):
        self.run_main("write", "fixture")
        path = os.path.join(self.root, split.LEDGER_DIR, "fixture.jsonl")
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
        pin = split.SOURCES["fixture"]["pin"]
        self.assertEqual(lines[0], '{"source":"fixture","file":"WORKFLOW.md","pin":"%s","settings":"fixture",'
                                   '"splitter":1,"cuts":{}}' % pin)
        entry = json.loads(next(line for line in lines if '"fx.step.1.background.1.s2"' in line))
        self.assertEqual(list(entry), ["id", "hash", "kinds", "outcome", "target", "detail", "why", "answer", "read"])
        self.assertEqual((entry["kinds"], entry["outcome"], entry["read"]), (["unmarked"], "pending", None))

    def test_compare_names_each_difference(self):
        self.run_main("write", "fixture")
        rows = self.ledger()
        cases = {
            "hash": lambda r: r[3].update(hash="0" * 16),
            "a piece with no entry": lambda r: r.pop(3),
            "an entry with no piece": lambda r: r.append(dict(r[3], id="fx.rule.9.9.s1")),
            "ledger pin": lambda r: r[0].update(pin="0000000"),
            "ledger splitter": lambda r: r[0].update(splitter=0),
            "ledger settings": lambda r: r[0].update(settings="other"),
            "an entry written twice": lambda r: r.append(dict(r[3])),
            "out of the source's order": lambda r: r.insert(2, r.pop(4)),
        }
        for words, edit in cases.items():
            with self.subTest(words=words):
                changed = json.loads(json.dumps(rows))
                edit(changed)
                self.save(changed)
                code, out = self.run_main("compare", "fixture")
                self.assertEqual(code, 1)
                self.assertIn(words, out)

    def test_compare_without_a_ledger_says_so(self):
        self.assertEqual(self.run_main("compare", "fixture"), (1, ""))

    def test_write_takes_cuts_and_keeps_marks_until_an_outcome(self):
        self.run_main("write", "fixture")
        rows = self.ledger()
        quoted = next(r for r in rows[1:] if r["kinds"])
        quoted["kinds"] = ["term"] * len(quoted["kinds"])
        self.save(rows)
        rule = "The lid is opened with the lever; the gauge is read twice; the card is filled in, signed, and filed."
        cuts = os.path.join(self.root, "cuts.json")
        with open(cuts, "w", encoding="utf-8") as f:
            json.dump({"fx.rule.1.1.s1": [rule.index("signed")]}, f)
        self.assertEqual(self.run_main("write", "fixture", "--cuts", cuts)[0], 0)
        rows = self.ledger()
        self.assertEqual(rows[0]["cuts"], {"fx.rule.1.1.s1": [rule.index("signed")]})
        self.assertEqual(next(r for r in rows[1:] if r["id"] == quoted["id"])["kinds"], quoted["kinds"])
        self.assertEqual(self.run_main("show", "fx.rule.1.1.s1.c4"), (0, "signed, and filed.\n"))
        self.assertEqual(self.run_main("compare", "fixture"), (0, ""))
        rows[3]["outcome"] = "kept"
        self.save(rows)
        self.assertEqual(self.run_main("write", "fixture")[0], 1)

    def test_a_moved_piece_keeps_its_marks_when_the_pin_moves(self):
        # #3, commit 3a: a new background before it shifts a quoted piece's key.
        self.run_main("write", "fixture")
        rows = self.ledger()
        moved = next(r for r in rows[1:] if r["id"] == "fx.step.1.background.1.s2")
        moved["kinds"] = ["owner"]
        self.save(rows)
        clone = os.path.join(self.root, "clone")
        path = os.path.join(clone, "WORKFLOW.md")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        with open(path, "w", encoding="utf-8") as f:
            f.write(text.replace("- **1.1 The lever.**", "- **1.0 The mat.** It is laid first.\n- **1.1 The lever.**"))
        git = ["git", "-C", clone, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "core.hooksPath=/dev/null"]
        env = split.clean_env()
        subprocess.run(git + ["commit", "-q", "-am", "a new background"], check=True, env=env, timeout=60)
        pin = subprocess.run(git + ["rev-parse", "HEAD"], check=True, env=env, capture_output=True, text=True).stdout.strip()
        split.SOURCES["fixture"]["pin"] = pin
        self.assertEqual(self.run_main("write", "fixture")[0], 0)
        rows = {r["id"]: r for r in self.ledger()[1:]}
        self.assertEqual(rows["fx.step.1.background.2.s2"]["hash"], moved["hash"])
        self.assertEqual(rows["fx.step.1.background.2.s2"]["kinds"], ["owner"])
        self.assertEqual(self.run_main("compare", "fixture"), (0, ""))

    def test_a_piece_whose_text_changed_at_its_key_loses_its_marks(self):
        # Guard (#3, commit 3a): a changed text is not the piece the marks were given to.
        self.run_main("write", "fixture")
        rows = self.ledger()
        marked = next(r for r in rows[1:] if r["id"] == "fx.step.1.background.1.s2")
        marked["kinds"] = ["owner"]
        self.save(rows)
        clone = os.path.join(self.root, "clone")
        path = os.path.join(clone, "WORKFLOW.md")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        with open(path, "w", encoding="utf-8") as f:
            f.write(text.replace('The helper said "Lift it.', 'The helper wrote "Lift it.'))
        git = ["git", "-C", clone, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "core.hooksPath=/dev/null"]
        env = split.clean_env()
        subprocess.run(git + ["commit", "-q", "-am", "a changed sentence"], check=True, env=env, timeout=60)
        pin = subprocess.run(git + ["rev-parse", "HEAD"], check=True, env=env, capture_output=True, text=True).stdout.strip()
        split.SOURCES["fixture"]["pin"] = pin
        self.assertEqual(self.run_main("write", "fixture")[0], 0)
        entry = next(r for r in self.ledger()[1:] if r["id"] == "fx.step.1.background.1.s2")
        self.assertNotEqual(entry["hash"], marked["hash"])
        self.assertEqual(entry["kinds"], ["unmarked"])

    def test_a_moved_piece_whose_hash_had_two_markings_stays_unmarked(self):
        # Guard: the old code carried nothing by hash.
        rows = [{"id": k, "hash": "h1", "kinds": [kind]} for k, kind in (("fx.a.s1", "owner"), ("fx.b.s1", "term"))]
        piece = split.Piece("fx.c.s1", '"x"', "h1", 1, [], [1])
        entry = json.loads(split.write_ledger(split.header("fixture"), [piece], rows).splitlines()[1])
        self.assertEqual(entry["kinds"], ["unmarked"])

    def test_show_prints_the_text_at_the_pin(self):
        self.assertEqual(self.run_main("show", "fx.rule.1.1.s1.c2"), (0, "the gauge is read twice;\n"))

    def test_a_kind_too_few_is_named(self):
        self.run_main("write", "fixture")
        path = os.path.join(self.root, split.LEDGER_DIR, "fixture.jsonl")
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
        rows = [json.loads(line) for line in lines]
        quoted = next(r for r in rows[1:] if r["kinds"])
        quoted["kinds"] = quoted["kinds"][:-1]
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(json.dumps(r, separators=(",", ":")) for r in rows) + "\n")
        code, out = self.run_main("compare", "fixture")
        self.assertEqual(code, 1)
        self.assertIn(quoted["id"] + ":", out)

    def test_clone_read_with_git_variables_set_as_in_a_hook(self):
        other = os.path.join(self.root, "other.git")
        os.makedirs(other)
        with mock.patch.dict(os.environ, {"GIT_DIR": other, "GIT_INDEX_FILE": os.path.join(other, "index")}):
            self.assertEqual(self.run_main("show", "fx.rule.1.1.s1.c2"), (0, "the gauge is read twice;\n"))

    def test_report_holds_every_piece(self):
        self.run_main("write", "fixture")
        self.assertEqual(self.run_main("report")[0], 0)
        with open(os.path.join(self.root, split.REPORT), encoding="utf-8") as f:
            report = f.read()
        self.assertIn("`fx.rule.1.1.s1.c2` (line 10, pending): the gauge is read twice;", report)
        self.assertIn("`fx.rule.1.2.s1` (line 11, pending, flags ref): A reading", report)
        self.assertIn("`fx.step.1.background.1.s2` (line 19, pending, quotes unmarked): The helper", report)
        rule = "The lid is opened with the lever; the gauge is read twice; the card is filled in, signed, and filed."
        self.assertIn("  - commas in `fx.rule.1.1.s1` at %s" % ", ".join(map(str, split.comma_offsets(rule))), report)


if __name__ == "__main__":
    unittest.main()


class Carry(unittest.TestCase):
    """33a (#33): a ledger carried to a new pin keeps every decision whose text it still finds."""

    OLD = """# Steps

## 1. Start

- **1.1** The lid is opened on a dry bench.
- **1.2** The card is filled in, signed, and filed.

### Where these come from

- **The bench.** A drop reached the gauge once.
- **The card.** It was lost twice.

## 2. Measure

- **2.1** The reading is written down.

### Where these come from

- **The reading.** It drifted.
"""

    def ledger(self, text, decisions):
        """A ledger at pin `old` of `text`'s pieces: each piece pending, or as `decisions` names it."""
        pcs = split.pieces("aa", split.parse(text))
        rows = []
        for p in pcs:
            row = dict.fromkeys(split.FIELDS)
            row.update(id=p.key, hash=p.hash, kinds=[], outcome="pending")
            row.update(decisions.get(p.key, {}))
            rows.append(row)
        return {"source": "one", "file": "WORKFLOW.md", "pin": "old", "cuts": {}}, rows

    def carry(self, new, decisions, old=OLD, cuts=None):
        head, rows = self.ledger(old, decisions)
        head["cuts"] = cuts or {}
        return split.carry("aa", head, rows, split.parse(old), split.parse(new),
                           {"source": "one", "file": "WORKFLOW.md", "pin": "new", "cuts": {}})

    KEPT = {"outcome": "kept", "target": "WORKFLOW.md#1. Start / Where these come from", "read": "r1"}

    def test_a_piece_whose_key_moved_keeps_its_decision_and_reading(self):
        # A bullet put before it moves "The card." from background 2 to 3; its text, and its step, are the same.
        new = self.OLD.replace("- **The bench.**", "- **A new case.** Something else.\n- **The bench.**")
        head, rows, keymap, lost = self.carry(new, {"aa.step.1.background.2.s1": self.KEPT})
        by = {r["id"]: r for r in rows}
        self.assertEqual(by["aa.step.1.background.3.s1"]["outcome"], "kept")
        self.assertEqual(by["aa.step.1.background.3.s1"]["read"], "r1")
        self.assertEqual(by["aa.step.1.background.1.s1"]["outcome"], "pending")
        self.assertEqual(keymap["aa.step.1.background.2.s1"], "aa.step.1.background.3.s1")
        self.assertEqual((head["pin"], lost), ("new", []))

    def test_changed_text_is_pending_and_the_old_line_is_kept_as_changed_upstream(self):
        new = self.OLD.replace("It was lost twice.", "It was lost three times.")
        head, rows, keymap, _ = self.carry(new, {"aa.step.1.background.2.s2": dict(self.KEPT, why=None)})
        by = {r["id"]: r for r in rows}
        self.assertEqual(by["aa.step.1.background.2.s2"]["outcome"], "pending")
        up = by["aa.step.1.background.2.s2@old"]
        self.assertEqual((up["outcome"], up["was"], up["target"]), (split.UPSTREAM, {"pin": "old", "outcome": "kept"}, self.KEPT["target"]))
        self.assertEqual(keymap["aa.step.1.background.2.s2"], "aa.step.1.background.2.s2@old")

    def test_a_pending_line_the_source_dropped_is_let_go(self):
        new = self.OLD.replace("- **The reading.** It drifted.\n", "")
        _, rows, keymap, _ = self.carry(new, {})
        self.assertFalse([r for r in rows if "@" in r["id"]])
        self.assertEqual(keymap, {})

    def test_the_same_text_in_two_steps_is_matched_by_step(self):
        old = self.OLD.replace("- **The reading.** It drifted.", "- **The bench.** A drop reached the gauge once.")
        new = old.replace("- **The bench.** A drop", "- **New.** Text.\n- **The bench.** A drop", 1)
        decisions = {"aa.step.1.background.1.s1": self.KEPT,
                     "aa.step.2.background.1.s1": dict(self.KEPT, target="WORKFLOW.md#2. Measure / Where these come from")}
        _, rows, _, _ = self.carry(new, decisions, old=old)
        by = {r["id"]: r for r in rows}
        self.assertEqual(by["aa.step.1.background.2.s1"]["target"], self.KEPT["target"])
        self.assertEqual(by["aa.step.2.background.1.s1"]["target"], "WORKFLOW.md#2. Measure / Where these come from")

    def test_one_text_in_one_step_with_two_decisions_is_settled_by_hand(self):
        old = self.OLD.replace("- **The card.** It was lost twice.", "- **The bench.** A drop reached the gauge once.")
        new = old.replace("## 1. Start\n\n- **1.1**", "## 1. Start\n\n- **1.0** First.\n- **1.1**")
        new = new.replace("- **The bench.** A drop", "- **New.** Text.\n- **The bench.** A drop", 1)
        decisions = {"aa.step.1.background.1.s1": self.KEPT, "aa.step.1.background.2.s1": dict(self.KEPT, target="rule.other")}
        with self.assertRaisesRegex(split.SplitError, "settled by hand: aa.step.1.background.2.s1, aa.step.1.background.3.s1 fit "):
            self.carry(new, decisions, old=old)
        same = {"aa.step.1.background.1.s1": self.KEPT, "aa.step.1.background.2.s1": dict(self.KEPT)}
        _, rows, _, _ = self.carry(new, same, old=old)
        self.assertEqual([r["outcome"] for r in rows if r["id"].startswith("aa.step.1.background.") and r["id"].endswith(".s1")], ["pending", "kept", "kept"])

    def test_a_sentences_comma_cuts_follow_it(self):
        # Rule 1.2 becomes 1.3: its sentence's key moves, and its comma cut goes with it.
        new = self.OLD.replace("- **1.2** The card", "- **1.2** A new rule.\n- **1.3** The card")
        cut = len("The card is filled in, ")
        head, rows, _, lost = self.carry(new, {}, cuts={"aa.rule.1.2.s1": [cut]})
        self.assertEqual((head["cuts"], lost), ({"aa.rule.1.3.s1": [cut]}, []))
        self.assertIn("aa.rule.1.3.s1.c2", [r["id"] for r in rows])
        changed = new.replace("signed, and filed", "signed and kept")
        head, _, _, lost = self.carry(changed, {}, cuts={"aa.rule.1.2.s1": [cut]})
        self.assertEqual((head["cuts"], lost), ({}, ["aa.rule.1.2.s1"]))

    def test_a_merged_target_follows_its_key(self):
        rows = [{"id": "bb.step.1.background.1.s1", "outcome": "merged", "target": "aa.step.1.background.2.s1"},
                {"id": "bb.rule.1.1.s1", "outcome": "kept", "target": "rule.drybench"}]
        self.assertEqual(split.rekey(rows, {"aa.step.1.background.2.s1": "aa.step.1.background.3.s1"}), 1)
        self.assertEqual([r["target"] for r in rows], ["aa.step.1.background.3.s1", "rule.drybench"])

    def test_the_ledger_written_keeps_was_and_compare_skips_lines_changed_upstream(self):
        new = self.OLD.replace("It was lost twice.", "It was lost three times.")
        head, rows, _, _ = self.carry(new, {"aa.step.1.background.2.s2": self.KEPT})
        text = split.ledger_text(dict(head, settings="one", splitter=split.SPLITTER_VERSION), rows)
        back = split.read_ledger(text)[1]
        self.assertEqual(back[-1]["was"], {"pin": "old", "outcome": "kept"})
        pcs = split.pieces("aa", split.parse(new))
        with mock.patch.dict(split.SOURCES, {"one": {"key": "aa", "file": "WORKFLOW.md", "pin": "new"}}, clear=True):
            diffs = split.compare(split.header("one"), pcs, text)
        self.assertEqual(diffs, [])

    def test_a_source_of_several_files_is_read_in_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, body in (("A.md", "# A\n\nOne.\n"), ("B.md", "# B\n\nTwo.\n")):
                with open(os.path.join(tmp, name), "w", encoding="utf-8") as f:
                    f.write(body)
            subprocess.run(["git", "-C", tmp, "init", "-q"], check=True, timeout=60, env=split.clean_env())
            subprocess.run(["git", "-C", tmp, "add", "A.md", "B.md"], check=True, timeout=60, env=split.clean_env())
            subprocess.run(["git", "-C", tmp, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c",
                            "core.hooksPath=/dev/null", "commit", "-qm", "s"], check=True, timeout=60, env=split.clean_env())
            self.assertEqual(split.read_source(tmp, "HEAD", ["A.md", "B.md"]), "# A\n\nOne.\n\n# B\n\nTwo.\n")
