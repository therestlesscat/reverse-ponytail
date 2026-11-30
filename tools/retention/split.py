"""The splitter: cuts a source WORKFLOW.md into blocks (and, from 0c, pieces).

A source is read at its pin and parsed whole. Lines are joined first: a line
indented under a bullet or a loop item continues it, whatever it starts with.
Each block then gets its part of a piece's key, as #2's plan defines it
("Lines and blocks"):

    heading      step.<step>.heading.<n>
    paragraph    step.<step>.paragraph.<n>   (an italic paragraph counts here too)
    loop item    loop.<n>
    rule         rule.<step>.<number>         (A.4 is rule.a.4)
    background   step.<step>.background.<n>

Anything else stops the parser in a source, naming its line. Read as a target,
the parser skips such blocks instead, and a bullet opening with an anchor and
its bold key (`- <a id="rule.x"></a>**rule.x:** `) is a rule keyed by that key.
"""

import re
from collections import namedtuple

# starts: one (offset into text, source line) per joined line, for 0c's messages.
Block = namedtuple("Block", "kind step key text line starts")


class SplitError(Exception):
    """A source holds a shape the splitter does not cut."""

    def __init__(self, line, message):
        super().__init__(f"line {line}: {message}")
        self.line = line


STEP_HEADING = re.compile(r"^## (\d+|A)\. ")
HEADING = re.compile(r"^#{1,6} ")
LOOP_ITEM = re.compile(r"^(\d+)\. ")
RULE = re.compile(r"^- \*\*(\d+|A)\.(\d+)\*\*(?:\s|$)")
KEYED_RULE = re.compile(r'^- <a id="((?:rule|localrule|setting|adapter)\.[a-z0-9.]+)"></a>\*\*\1:\*\*(?:\s|$)')
BULLET = re.compile(r"^- ")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
UNKNOWN = [
    (re.compile(r"^\|"), "a table"),
    (re.compile(r"^>"), "a quote block"),
    (re.compile(r"^(    |\t)"), "indented text"),
    (re.compile(r"^[*+] "), "a bullet not written with -"),
    (re.compile(r"^\d+\) "), "a numbered item written with )"),
    (re.compile(r"^<"), "HTML"),
    (re.compile(r"^(-{3,}|={3,}|\*{3,}|_{3,})\s*$"), "a rule line or a heading underline"),
]


def _unknown(raw):
    if FENCE.match(raw):
        return "a code fence"
    for pattern, name in UNKNOWN:
        if pattern.match(raw):
            return name
    return None


def _italic(text):
    """A paragraph that is all italics: one *...* span, no other mark inside."""
    return len(text) > 2 and text[0] == "*" and text[-1] == "*" and "*" not in text[1:-1]


def parse(text, target=False):
    """Return the blocks of `text` in order. `target` reads a file of this repository."""
    lines = text.replace("\r\n", "\n").split("\n")
    blocks, keys, counts = [], set(), {}
    step = "0"
    in_loop = False
    cur = None  # [kind, key, parts, starts, line]; kind "skip" is a target's unknown block

    def count(kind):
        counts[(step, kind)] = counts.get((step, kind), 0) + 1
        return counts[(step, kind)]

    def open_block(kind, key, part, n):
        nonlocal cur
        flush()
        if key in keys:
            raise SplitError(n, f"the key {key} is used twice")
        keys.add(key)
        cur = [kind, key, [part], [(0, n)], n]

    def add(part, n):
        if cur[2] == [""]:  # a rule whose text starts on the next line
            cur[2][0], cur[3][0] = part, (0, n)
            return
        offset = sum(len(p) + 1 for p in cur[2])
        cur[2].append(part)
        cur[3].append((offset, n))

    def flush():
        nonlocal cur
        if cur and cur[0] != "skip":
            kind, key, parts, starts, line = cur
            text = " ".join(parts)
            if kind == "paragraph" and _italic(text):
                kind = "italic"
            blocks.append(Block(kind, step, key, text, line, tuple(starts)))
        cur = None

    def stop_or_skip(n, what):
        nonlocal cur
        if not target:
            raise SplitError(n, f"{what} is not cut in a source")
        flush()
        cur = ["skip"]

    i = 0
    while i < len(lines):
        raw, n = lines[i], i + 1
        i += 1
        if not raw.strip():
            flush()
            continue
        if raw[0] in " \t" and cur and cur[0] in ("loop", "rule", "background", "skip"):
            if cur[0] != "skip":
                add(raw.strip(), n)
            continue
        fence = FENCE.match(raw)
        if fence:
            stop_or_skip(n, "a code fence")
            mark = fence.group(1)
            while i < len(lines) and not re.match(r"^ {0,3}" + re.escape(mark[0]) + "{" + str(len(mark)) + r",}\s*$", lines[i]):
                i += 1
            if i == len(lines):
                raise SplitError(n, "a code fence that is never closed")
            i += 1
            flush()
            continue
        if raw[0] in " \t" and not (cur and cur[0] == "paragraph" and not raw.startswith(("    ", "\t"))):
            stop_or_skip(n, "indented text outside a bullet or a loop item")
            continue
        what = _unknown(raw)
        if what:
            stop_or_skip(n, what)
            continue
        if HEADING.match(raw):
            flush()
            m = STEP_HEADING.match(raw)
            if m:
                step = m.group(1).lower()
            in_loop = raw.rstrip() == "## The loop"
            open_block("heading", f"step.{step}.heading.{count('heading')}", raw.lstrip("#").strip(), n)
            flush()
            continue
        m = LOOP_ITEM.match(raw)
        if m:
            if not in_loop:
                stop_or_skip(n, "a numbered item outside \"The loop\"")
                continue
            open_block("loop", f"loop.{m.group(1)}", raw[m.end():].strip(), n)
            continue
        m = KEYED_RULE.match(raw) if target else None
        if m:
            open_block("rule", m.group(1), raw[m.end():].strip(), n)
            continue
        m = RULE.match(raw)
        if m:
            rule_step = m.group(1).lower()
            if rule_step != step and not target:
                raise SplitError(n, f"rule {m.group(1)}.{m.group(2)} sits under step {step}")
            open_block("rule", f"rule.{rule_step}.{m.group(2)}", raw[m.end():].strip(), n)
            continue
        if BULLET.match(raw):
            open_block("background", f"step.{step}.background.{count('background')}", raw[2:].strip(), n)
            continue
        if cur and cur[0] == "paragraph":
            add(raw.strip(), n)
            continue
        if cur and cur[0] != "skip":
            if not target:
                raise SplitError(n, "text at the left margin right after a bullet")
            add(raw.strip(), n)
            continue
        open_block("paragraph", f"step.{step}.paragraph.{count('paragraph')}", raw.strip(), n)
    flush()
    return blocks
