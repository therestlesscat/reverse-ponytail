"""0b: lines joined, blocks and their keys (#2's plan, "Checks" of 0b)."""

import os
import unittest

import split

HERE = os.path.dirname(__file__)


def fixture(name):
    with open(os.path.join(HERE, "fixtures", name), encoding="utf-8") as f:
        return f.read()


def by_key(blocks):
    return {b.key: b for b in blocks}


class LoopItems(unittest.TestCase):
    # Check 1: a loop item with an indented line and a *Gate:* line.
    def test_number_is_the_anchor_and_lines_are_one_block(self):
        blocks = by_key(split.parse(fixture("source.md")))
        item = blocks["loop.2"]
        self.assertEqual(item.kind, "loop")
        self.assertEqual(
            item.text,
            "**Measure** - read the gauge twice, and write both readings on the card."
            " *Gate:* the second reading's yes.",
        )
        self.assertEqual(blocks["loop.1"].text, "**Start** - open the tool.")

    def test_numbered_item_outside_the_loop_stops(self):
        with self.assertRaises(split.SplitError) as e:
            split.parse("## 1. Start\n\n1. A list where none belongs.\n")
        self.assertEqual(e.exception.line, 3)


class Wrapping(unittest.TestCase):
    # Check 2: wrapped bullets, continuation lines, a code span over a wrap.
    def test_wrapped_bullet_equals_one_line(self):
        wrapped = split.parse("- **1.1 T.** One two\n  three four\n  five six\n  seven.\n")
        flat = split.parse("- **1.1 T.** One two three four five six seven.\n")
        self.assertEqual([b.text for b in wrapped], [b.text for b in flat])

    def test_continuation_starting_dash_or_hash_stays(self):
        blocks = by_key(split.parse(fixture("source.md")))
        text = blocks["step.1.background.1"].text
        self.assertIn("for a week. - the bench now has a mat, numbered #12 in the store's list.", text)
        self.assertNotIn("step.1.background.3", blocks)

    def test_code_span_over_a_wrap_is_one_span(self):
        rule = by_key(split.parse(fixture("source.md")))["rule.a.1"]
        self.assertIn("`measure --twice --card`", rule.text)

    def test_wrapped_paragraph_is_one_block(self):
        para = by_key(split.parse(fixture("source.md")))["step.0.paragraph.1"]
        self.assertEqual(para.text, "An opening paragraph about the tool, wrapped over two lines at the left margin.")

    def test_margin_text_right_after_a_bullet_stops(self):
        with self.assertRaises(split.SplitError):
            split.parse("- **1.1** A rule.\nNot indented.\n")


class RulesAndBackgrounds(unittest.TestCase):
    # Check 3: a bold number alone is a rule; a bold title is a background bullet.
    def test_rule_and_titled_bullets(self):
        blocks = by_key(split.parse(fixture("source.md")))
        self.assertEqual(blocks["rule.1.1"].kind, "rule")
        self.assertEqual(blocks["rule.1.1"].text, "The tool is opened only on a dry bench.")
        self.assertEqual(blocks["rule.a.1"].step, "a")
        first, second = blocks["step.1.background.1"], blocks["step.1.background.2"]
        self.assertEqual((first.kind, second.kind), ("background", "background"))
        self.assertTrue(first.text.startswith("**1.1 The dry bench.**"))
        self.assertTrue(second.text.startswith("**1.1, 1.2 Two rules, one bullet.**"))

    def test_italic_paragraph_counts_as_a_paragraph(self):
        note = by_key(split.parse(fixture("source.md")))["step.1.paragraph.1"]
        self.assertEqual((note.kind, note.text), ("italic", "*Backs 1.1.*"))


class KeysAndLines(unittest.TestCase):
    def test_a_key_used_twice_stops(self):
        for text in ("- **1.1** One.\n- **1.1** Two.\n", "## The loop\n\n1. One.\n1. Two.\n"):
            with self.subTest(text=text), self.assertRaises(split.SplitError):
                split.parse(("## 1. Start\n\n" if "**" in text else "") + text)

    def test_rule_under_another_step_stops(self):
        with self.assertRaises(split.SplitError):
            split.parse("## 2. Second\n\n- **1.1** Out of place.\n")

    def test_rule_with_its_text_on_the_next_line(self):
        rule = split.parse("## 2. Two\n\n- **2.1**\n  Its text.\n")[1]
        self.assertEqual((rule.key, rule.text), ("rule.2.1", "Its text."))

    def test_each_joined_line_keeps_its_place(self):
        bullet = by_key(split.parse(fixture("source.md")))["step.1.background.1"]
        self.assertEqual(bullet.line, 22)
        self.assertEqual([line for _, line in bullet.starts], [22, 23, 24, 25])
        offset = bullet.starts[2][0]
        self.assertTrue(bullet.text[offset:].startswith("- the bench now has a mat"))

    def test_loop_heading_with_trailing_space_and_crlf(self):
        blocks = split.parse("## The loop \r\n\r\n1. **One** - first.\r\n")
        self.assertEqual(blocks[1].key, "loop.1")

    def test_loop_ends_at_the_next_heading(self):
        with self.assertRaises(split.SplitError):
            split.parse("## The loop\n\n1. One.\n\n## 1. Start\n\n2. Two.\n")

    def test_bold_or_mixed_paragraph_is_not_italic(self):
        for text in ("**Bold all through.**\n", "*Backs 1.1.* and more *x*\n"):
            with self.subTest(text=text):
                self.assertEqual(split.parse(text)[0].kind, "paragraph")


class Headings(unittest.TestCase):
    # Check 4: two headings in one step.
    def test_headings_counted_in_their_step(self):
        blocks = by_key(split.parse(fixture("source.md")))
        self.assertEqual(blocks["step.1.heading.1"].text, "1. Start")
        self.assertEqual(blocks["step.1.heading.2"].text, "Where these come from")
        self.assertEqual(blocks["step.0.heading.1"].text, "The steps of a made-up tool")
        self.assertEqual(blocks["step.0.heading.2"].text, "The loop")


class UnknownBlocks(unittest.TestCase):
    # Check 5: a table stops the splitter, naming its line; read as a target, it is skipped.
    def test_table_stops_a_source(self):
        with self.assertRaises(split.SplitError) as e:
            split.parse(fixture("target.md"))
        self.assertEqual(e.exception.line, 7)

    def test_target_skips_table_and_code_block(self):
        blocks = split.parse(fixture("target.md"), target=True)
        self.assertEqual(
            [(b.kind, b.key) for b in blocks],
            [("heading", "step.0.heading.1"), ("heading", "step.1.heading.1"),
             ("rule", "rule.drybench"), ("rule", "rule.1.2")],
        )

    def test_other_unknown_blocks_stop_a_source(self):
        for text, line in (("> a quote\n", 1), ("```\ncode\n```\n", 1), ("Text.\n\n    indented\n", 3),
                           ("* star\n", 1), ("1) item\n", 1), ("<!-- note -->\n", 1), ("Title\n---\n", 2),
                           ("## 1. One\n\n- **1.1** A rule.\n\n  more of it\n", 5), ("## 1. One\n\n1. not the loop\n", 3)):
            with self.subTest(text=text), self.assertRaises(split.SplitError) as e:
                split.parse(text)
            self.assertEqual(e.exception.line, line)

    def test_target_skips_lists_and_reads_lazy_lines(self):
        text = "1. read this\n2. then that\n   more\n\n- a bullet\nlazy line\n"
        blocks = split.parse(text, target=True)
        self.assertEqual([(b.kind, b.text) for b in blocks], [("background", "a bullet lazy line")])

    def test_fence_closes_on_its_own_length_only(self):
        text = "````\n```\n- **9.9** inside\n````\n- **1.2** after\n"
        self.assertEqual([b.key for b in split.parse(text, target=True)], ["rule.1.2"])
        with self.assertRaises(split.SplitError):
            split.parse("```\n- **1.2** lost\n", target=True)

    def test_keyed_rule_needs_matching_keys(self):
        blocks = split.parse('- <a id="rule.a"></a>**rule.b:** Text.\n', target=True)
        self.assertEqual(blocks[0].kind, "background")

    def test_keyed_rule_in_a_target(self):
        rule = by_key(split.parse(fixture("target.md"), target=True))["rule.drybench"]
        self.assertEqual(rule.text, "The tool is opened only on a dry bench.")


if __name__ == "__main__":
    unittest.main()
