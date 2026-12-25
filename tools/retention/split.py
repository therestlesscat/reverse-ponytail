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

A source whose backgrounds sit in a file of their own (#33) has a second part,
from the heading BG_START on, read in place of each step's backgrounds: its
step and entry labels, its "See" lines, a rule's closing pointer to its entry
and an italic line its step already showed are layout; the rest is keyed by
entry:

    bullet       bg.<step>.<rule>.b<n>
    paragraph    bg.<step>.<rule>.p<n>       (the part's own note: bg.0.0.p<n>)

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
# A rule's closing pointer to its backgrounds (#27) is layout, as a rule's number is in a source: a
# target's rule is read without it, so a pointer added to a rule changes none of its pieces.
# A source whose backgrounds sit in a file of their own (#33, model-manager since its 698a513): that
# part of the file starts at this heading, its steps and entries are named by labels, and a rule ends
# with a pointer to its entry. The labels and pointers are layout, as a rule's number is.
BG_START = "## The loop, from WORKFLOW.md"
BG_STEP = re.compile(r"^### workflow\.(\d+|A)\.[a-z]+ - ")
BG_ENTRY = re.compile(r"^\*\*workflow\.(?:\d+|A)\.[a-z]+\.(\d+)\*\*\s*$")
BG_SEE = re.compile(r"^See workflow\.")
STEP_END = re.compile(r"^\*Where these come from: `BACKGROUND\.md`, workflow\.(?:\d+|A)\.[a-z]+\.\*$")
SOURCE_POINTER = re.compile(r"\s*\(background: `BACKGROUND\.md`, workflow\.(?:\d+|A)\.[a-z]+\.\d+\)$")
POINTER = re.compile(r"\s+Background: \[(?:step (?:\d+|A)|the loop)\]\(WORKFLOW-BACKGROUND\.md#background\.[a-z0-9]+\)"
                     r"(?:, \[(?:step (?:\d+|A)|the loop)\]\(WORKFLOW-BACKGROUND\.md#background\.[a-z0-9]+\))*\.$")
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
    # The backgrounds part of a source (BG_START on): the entry each block sits under, its counters, and
    # the italic lines each step has shown, as the regrouping by rule copies an italic line.
    bg = {"on": False, "entry": "0", "b": 0, "p": 0, "seen": {}}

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
            if target and kind == "rule":
                text = POINTER.sub("", text)
            if not target and kind == "rule":
                text = SOURCE_POINTER.sub("", text)
            if kind == "paragraph" and _italic(text):
                kind = "italic"
            seen = bg["seen"].setdefault(step, set()) if bg["on"] and kind == "italic" else None
            if seen is None or text not in seen:
                if seen is not None:
                    seen.add(text)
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
        if not target:
            if raw.rstrip() == BG_START:
                flush()
                bg.update(on=True, entry="0", b=0, p=0)
                step = "0"
                continue
            if STEP_END.match(raw.rstrip()):
                flush()
                continue
            if bg["on"]:
                m = BG_STEP.match(raw)
                if m:
                    flush()
                    step = m.group(1).lower()
                    bg.update(entry="0", b=0, p=0)
                    continue
                m = BG_ENTRY.match(raw)
                if m:
                    flush()
                    bg.update(entry=m.group(1), b=0, p=0)
                    continue
                if BG_SEE.match(raw):
                    flush()
                    continue
                if BULLET.match(raw):
                    bg["b"] += 1
                    open_block("background", f"bg.{step}.{bg['entry']}.b{bg['b']}", raw[2:].strip(), n)
                    continue
                if not (cur and cur[0] == "paragraph") and not HEADING.match(raw) and not _unknown(raw):
                    bg["p"] += 1
                    open_block("paragraph", f"bg.{step}.{bg['entry']}.p{bg['p']}", raw.strip(), n)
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
            open_block("heading", f"step.{step}.heading.{count('heading')}", titled(raw.lstrip("#").strip()), n)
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


# ---- Pieces (0c) -------------------------------------------------------------

import hashlib
import json
import os
import subprocess
import sys

SPLITTER_VERSION = 1
SOURCES = {
    "model-manager": {"key": "mm", "file": ["WORKFLOW.md", "BACKGROUND.md#The loop, from WORKFLOW.md"], "pin": "fd7fc15"},
    "agent-review.nvim": {"key": "ar", "file": "WORKFLOW.md", "pin": "c8ca5af"},
}
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SETTINGS = os.path.join(".reverse-ponytail", "sources.local.json")
LEDGER_DIR = os.path.join("tools", "retention", "ledger")
REPORT = os.path.join("work", "retention", "report.md")

Piece = namedtuple("Piece", "key text hash line flags quotes")
REF = re.compile(
    r"\b(this file|here|above|below|this repository)\b|\bsteps? \d|\b\d+\.\d+\b|\bA\.\d+\b|(?<![\w/.-])#\d+",
    re.IGNORECASE,
)
QUOTE = re.compile(r'"[^"]*"')


def text_hash(text):
    return hashlib.sha256(" ".join(text.split()).encode("utf-8")).hexdigest()[:16]


def _code_spans(text):
    """Return (start, end) of each code span, as CommonMark matches backtick runs."""
    spans, i = [], 0
    while i < len(text):
        if text[i] != "`":
            i += 1
            continue
        j = i
        while j < len(text) and text[j] == "`":
            j += 1
        run = text[i:j]
        close = re.compile(r"(?<!`)" + run + r"(?!`)").search(text, j)
        if not close:
            i = j
            continue
        spans.append((i, close.end()))
        i = close.end()
    return spans


def _plain(text):
    """The text with every code span blanked out, so its marks cut nothing."""
    chars = list(text)
    for a, b in _code_spans(text):
        chars[a:b] = " " * (b - a)
    return "".join(chars)


def sentence_ends(text, line=0):
    """Offsets where a sentence of `text` ends (#2's plan, "Pieces")."""
    plain = _plain(text)
    if plain.count('"') % 2:
        raise SplitError(line, "an odd number of quote marks")
    ends, in_quote, i = [], False, 0
    while i < len(plain):
        ch = plain[i]
        if ch == '"':
            in_quote = not in_quote
        elif ch in ".?!" and not (in_quote and plain[i + 1:i + 2] != '"'):
            if ch == "." and (plain[i - 1:i] == "." or plain[i + 1:i + 2] == "."):
                i += 1
                continue
            j, closed_quote = i + 1, False
            while j < len(plain) and plain[j] in '")*':
                if plain[j] == '"':
                    if not in_quote:
                        break
                    in_quote, closed_quote = False, True
                j += 1
            nxt = plain[j:].lstrip()[:1]
            if (j == len(plain) or plain[j].isspace()) and not (closed_quote and (nxt.islower() or nxt == "(")):
                if j < len(plain):
                    ends.append(j)
                i = j
                continue
            i = j
            continue
        i += 1
    return ends


def _cut(text, offsets):
    out, start = [], 0
    for end in offsets:
        out.append(text[start:end].strip())
        start = end
    out.append(text[start:].strip())
    return [p for p in out if p]


def _marks_after(sentence, mark):
    """Offsets after each `mark` and a space, outside code and quotes."""
    plain, cuts, in_quote = _plain(sentence), [], False
    for i, ch in enumerate(plain):
        if ch == '"':
            in_quote = not in_quote
        elif ch == mark and not in_quote and plain[i + 1:i + 2] == " ":
            cuts.append(i + 1)
    return cuts


def clause_cuts(sentence):
    """Offsets after each "; " outside code and quotes."""
    return _marks_after(sentence, ";")


def comma_offsets(sentence):
    """Offsets a comma cut may name: after each ", " outside code and quotes."""
    return [i + 1 for i in _marks_after(sentence, ",")]


def rule_sentences(source_key, blocks):
    """(sentence key, sentence) of every rule sentence, as comma cuts name them."""
    for b in blocks:
        if b.kind == "rule":
            for s, sentence in enumerate(_cut(b.text, sentence_ends(b.text, b.line)), 1):
                yield f"{source_key}.{b.key}.s{s}", sentence


def _line_of(block, offset):
    line = block.line
    for start, n in block.starts:
        if start <= offset:
            line = n
    return line


def pieces(source_key, blocks, cuts=None):
    """Cut blocks into pieces. `cuts` maps a sentence key to the comma offsets marked for it."""
    cuts = cuts or {}
    allowed = dict(rule_sentences(source_key, blocks))
    for key, offsets in cuts.items():
        if key not in allowed:
            raise SplitError(0, f"comma cut for {key}, which is not a rule sentence of this source")
        bad = [m for m in offsets if m not in comma_offsets(allowed[key])]
        if bad:
            raise SplitError(0, f"comma cut {bad[0]} of {key} is not right after a comma outside code and quotes")
    out = []
    for b in blocks:
        if b.kind == "heading":
            out.append(_piece(f"{source_key}.{b.key}", b.text, b, 0))
            continue
        pos = 0
        for s, sentence in enumerate(_cut(b.text, sentence_ends(b.text, b.line)), 1):
            offset = b.text.index(sentence, pos)
            pos = offset + len(sentence)
            key = f"{source_key}.{b.key}.s{s}"
            marks = sorted(set(clause_cuts(sentence) + cuts.get(key, [])) if b.kind == "rule" else [])
            parts = _cut(sentence, marks)
            for c, part in enumerate(parts, 1):
                at = offset + sentence.index(part)
                out.append(_piece(key + (f".c{c}" if len(parts) > 1 else ""), part, b, at))
    return out


def _piece(key, text, block, offset):
    flags = ["ref"] if REF.search(text) else []
    quotes = [len(q.split()) for q in QUOTE.findall(_plain(text))]
    return Piece(key, text, text_hash(text), _line_of(block, offset), flags, quotes)


# ---- The ledger (0c) -----------------------------------------------------------

FIELDS = ("id", "hash", "kinds", "outcome", "target", "detail", "why", "answer", "read")


def header(name, cuts=None):
    src = SOURCES[name]
    return {"source": name, "file": src["file"], "pin": src["pin"], "settings": name,
            "splitter": SPLITTER_VERSION, "cuts": cuts or {}}


def write_ledger(head, pcs, old=None):
    """The ledger text: every piece pending, or as `old` holds it where its key and hash still match.
    A piece with no match at its key - its key moved, as when a new block before it shifts its
    number, or it is new - takes the quote kinds of the old entries of its hash when they all
    agree (#3, commit 3a)."""
    by_hash = {}
    for e in old or []:
        by_hash.setdefault(e["hash"], []).append(e)
    old = {e["id"]: e for e in (old or [])}
    lines = [json.dumps(head, separators=(",", ":"))]
    for p in pcs:
        entry = dict.fromkeys(FIELDS)
        entry.update(id=p.key, hash=p.hash, kinds=["unmarked"] * len(p.quotes), outcome="pending")
        kept = old.get(p.key)
        if kept and kept["hash"] == p.hash and len(kept["kinds"]) == len(p.quotes):
            entry = {f: kept.get(f) for f in FIELDS}
        else:
            marks = {tuple(e["kinds"]) for e in by_hash.get(p.hash, []) if len(e["kinds"]) == len(p.quotes)}
            if len(marks) == 1:
                entry["kinds"] = list(marks.pop())
        lines.append(json.dumps(entry, separators=(",", ":")))
    return "\n".join(lines) + "\n"


# ---- Carrying a ledger across pins (#33, commit 33a) ------------------------------

UPSTREAM = "changed upstream"
# The fields that say what became of a piece: two old lines of one text that agree on all of them are
# the same decision, and either may be carried; two that differ are settled by hand.
DECISION = ("kinds", "outcome", "target", "detail", "why", "answer")


def step_of(key):
    """The step a piece's key places it in: `aa.rule.2.3.s1`, `aa.step.2.background.4.s1` and
    `aa.bg.2.3.b1.s1` are step 2; anything else, as the loop's lines, is step 0."""
    m = re.match(r"^\w+\.(?:rule|step|bg)\.(\w+)\.", key)
    return m.group(1) if m else "0"


def _match(new, old):
    """{new key: old key} for each new (key, hash) whose hash and step fit one old (key, hash) not taken:
    first those at the same key, then by hash and step. Several that fit are left out."""
    out, taken = {}, set()
    old_at = dict(old)
    for key, h in new:
        if old_at.get(key) == h:
            out[key] = key
            taken.add(key)
    by = {}
    for key, h in old:
        if key not in taken:
            by.setdefault((h, step_of(key)), []).append(key)
    for key, h in new:
        if key in out:
            continue
        fits = [k for k in by.get((h, step_of(key)), []) if k not in taken]
        if len(fits) == 1:
            out[key] = fits[0]
            taken.add(fits[0])
    return out


def unmoved_rules(source_key, old_blocks, new_blocks):
    """The rules whose number holds the same rule at both pins (#33): of the new rules in its step, the one
    sharing the most sentences with an old rule has that rule's number, and no other shares as many. A rule
    put in before others moves their numbers, so a number alone does not say which rule it is."""
    def rules(blocks):
        out = {}
        for k, s in rule_sentences(source_key, blocks):
            out.setdefault(k.rsplit(".s", 1)[0], set()).add(text_hash(s))
        return out
    old, new = rules(old_blocks), rules(new_blocks)
    same = set()
    for r, hashes in old.items():
        overlap = {n: len(hashes & h) for n, h in new.items() if step_of(n) == step_of(r)}
        best = max(overlap.values(), default=0)
        if best and overlap.get(r) == best and sum(1 for v in overlap.values() if v == best) == 1:
            same.add(r)
    return same


def carry(source_key, old_head, old_entries, old_blocks, new_blocks, new_head):
    """The ledger of a source moved to a new pin (#33): (header, entries, key map, cuts lost).

    The old sentences' comma cuts follow their sentences, matched by hash and step, as the cuts are
    keyed by sentence. Then each new piece takes the old line of its key and hash; else the one old
    line of its hash in its step; else it is pending. Old lines of one hash in one step that agree on
    every decision field are the same decision, taken in order; ones that differ stop the carry, to be
    settled by hand. An old line no piece takes keeps its decision as changed upstream, its key marked
    with its old pin (`<key>@<pin>`) and `was` naming that pin, its outcome, the files it was read from
    and its sentence's comma cuts, so its text can be read back (old_pieces); a pending one is let go,
    as it held no decision. The key map gives each old key its new one, for the targets that name
    piece keys (rekey)."""
    old_cuts = old_head.get("cuts", {})
    sentences = _match([(k, text_hash(s)) for k, s in rule_sentences(source_key, new_blocks)],
                       [(k, text_hash(s)) for k, s in rule_sentences(source_key, old_blocks)])
    back = {o: n for n, o in sentences.items()}
    cuts = {back[k]: v for k, v in old_cuts.items() if k in back}
    lost = sorted(k for k in old_cuts if k not in back)
    new_pcs = pieces(source_key, new_blocks, cuts)
    live = [e for e in old_entries if e.get("outcome") != UPSTREAM]
    old_by_id = {e["id"]: e for e in live}
    taken, keymap, out, unsettled = set(), {}, [], []
    by = {}
    for e in live:
        by.setdefault((e["hash"], step_of(e["id"])), []).append(e)
    # One text in one step whose old lines hold different decisions. A rule's key is its rule's number,
    # so a rule piece at its old key and hash is the same piece, where its rule did not move (unmoved_rules);
    # any other key is a place, and two lines
    # of one text can trade places. What is left once the rules are taken is paired only where every
    # place is unchanged or a single old line remains; else no pairing is sure, and it is settled by hand.
    differing = {g for g, es in by.items() if any(any(e.get(f) != es[0].get(f) for f in DECISION) for e in es[1:])}
    new_by = {}
    for p in new_pcs:
        new_by.setdefault((p.hash, step_of(p.key)), []).append(p.key)
    exact = {p.key for p in new_pcs if p.key in old_by_id and old_by_id[p.key]["hash"] == p.hash}
    unmoved = unmoved_rules(source_key, old_blocks, new_blocks)
    trusted = lambda k: k in exact and ".rule." in k and k.split(".s")[0] in unmoved  # noqa: E731
    unsure = set()
    for g in differing:
        olds = [e for e in by[g] if not trusted(e["id"])]
        news = [k for k in new_by.get(g, []) if not trusted(k)]
        if sorted(news) == sorted(e["id"] for e in olds):
            continue  # every place unchanged: each line stays where it was
        exact -= {e["id"] for e in olds}  # a place's match proves nothing once places moved
        decisions = {tuple(json.dumps(e.get(f), sort_keys=True) for f in DECISION) for e in olds}
        # Different decisions, or more new places than old lines: which piece takes which is a guess.
        if news and (len(decisions) > 1 or (olds and len(news) > len(olds))):
            unsure.add(g)
            unsettled.append(f"{', '.join(news)} fit {', '.join(e['id'] for e in olds)}")
    taken.update(exact)
    for p in new_pcs:
        entry = old_by_id[p.key] if p.key in exact else None
        if entry is None:
            fits = [e for e in by.get((p.hash, step_of(p.key)), []) if e["id"] not in taken]
            if (p.hash, step_of(p.key)) in unsure:
                pass  # named above, settled by hand
            elif fits:
                entry = fits[0]
                taken.add(entry["id"])
                keymap[entry["id"]] = p.key
        if entry is not None and len(entry.get("kinds") or []) == len(p.quotes):
            new = {f: entry.get(f) for f in FIELDS}
            new["id"] = p.key
        else:
            new = dict.fromkeys(FIELDS)
            new.update(id=p.key, hash=p.hash, kinds=["unmarked"] * len(p.quotes), outcome="pending")
        out.append(new)
    if unsettled:
        raise SplitError(0, "pieces whose text fits old lines of different decisions, to be settled by hand: "
                            + "; ".join(unsettled))
    pin = old_head["pin"]
    for e in live:
        if e["id"] in taken or e.get("outcome") == "pending":
            continue
        up = {f: e.get(f) for f in FIELDS}
        was = {"pin": pin, "outcome": e.get("outcome"), "file": old_head["file"]}
        sentence = re.sub(r"\.c\d+$", "", e["id"])
        if sentence in old_cuts:
            was["cuts"] = {sentence: old_cuts[sentence]}
        up.update(id=f"{e['id']}@{pin}", outcome=UPSTREAM, was=was)
        keymap[e["id"]] = up["id"]
        out.append(up)
    out += [e for e in old_entries if e.get("outcome") == UPSTREAM]
    head = dict(new_head, cuts=cuts)
    return head, out, keymap, lost


def old_pieces(source_key, clone, entries):
    """The piece each line changed upstream was cut from (#33), read back from its source at the pin,
    files and cuts its `was` names: {line id: piece}, or None for a line whose text is not there with
    its hash, or a message naming the pin that cannot be read. The leak check and the count of its quotes
    read these, as the source's current text no longer holds them."""
    groups, found = {}, {}
    for e in entries:
        was = e.get("was")
        if e.get("outcome") != UPSTREAM:
            continue
        found[e["id"]] = None
        if not isinstance(was, dict) or not was.get("pin") or not was.get("file"):
            continue
        groups.setdefault((was["pin"], json.dumps(was["file"])), []).append(e)
    for (pin, file), es in groups.items():
        cuts = {}
        for e in es:
            cuts.update(e["was"].get("cuts") or {})
        try:
            pcs = {p.key: p for p in pieces(source_key, parse(read_source(clone, pin, json.loads(file))), cuts)}
        except SplitError as err:
            for e in es:
                found[e["id"]] = f"its source cannot be read at {pin}: {err}"
            continue
        for e in es:
            p = pcs.get(e["id"].rsplit("@", 1)[0])
            if p is not None and p.hash == e.get("hash"):
                found[e["id"]] = p
    return found


def rekey(entries, keymap):
    """Each target that is a piece key moved by the key map names its new key; the number moved."""
    moved = 0
    for e in entries:
        if e.get("target") in keymap:
            e["target"] = keymap[e["target"]]
            moved += 1
    return moved


def ledger_text(head, entries):
    """A ledger's text: the header, then each entry, its fields in order, and `was` last where it has one."""
    lines = [json.dumps(head, separators=(",", ":"))]
    for e in entries:
        row = {f: e.get(f) for f in FIELDS}
        if "was" in e:
            row["was"] = e["was"]
        lines.append(json.dumps(row, separators=(",", ":")))
    return "\n".join(lines) + "\n"


def repin(name, root=ROOT, out=sys.stdout):
    """`split.py repin <source>` (#33): the source's ledger moved from the pin and files its header names
    to those SOURCES names, as carry() moves it, and every target in both ledgers that names a moved key
    following it. Prints what moved, what is pending, what changed upstream and the comma cuts lost."""
    with open(os.path.join(root, SETTINGS), encoding="utf-8") as f:
        clone = json.load(f)["sources"][name]
    paths = {n: os.path.join(root, LEDGER_DIR, f"{n}.jsonl") for n in SOURCES}
    ledgers = {}
    for n, path in paths.items():
        with open(path, encoding="utf-8") as f:
            ledgers[n] = read_ledger(f.read())
    old_head, entries = ledgers[name]
    src = SOURCES[name]
    if old_head.get("pin") == src["pin"] and old_head.get("file") == src["file"]:
        print(f"{name}'s ledger is already at {src['pin']}", file=out)
        return 0
    old_blocks = parse(read_source(clone, old_head["pin"], old_head["file"]))
    new_blocks = parse(read_source(clone, src["pin"], src["file"]))
    head, rows, keymap, lost = carry(src["key"], old_head, entries, old_blocks, new_blocks, header(name))
    ledgers[name] = (head, rows)
    moved = sum(rekey(es, keymap) for _, es in ledgers.values())
    for n, (h, es) in ledgers.items():
        with open(paths[n], "w", encoding="utf-8", newline="\n") as f:
            f.write(ledger_text(h, es))
    count = lambda o: sum(1 for e in rows if e.get("outcome") == o)
    print(f"{name}: {old_head['pin']} to {src['pin']}: {len(rows)} lines, "
          f"{sum(1 for k, v in keymap.items() if not v.endswith('@' + old_head['pin']))} keys moved, "
          f"{count('pending')} pending, {count(UPSTREAM)} changed upstream, {moved} targets moved", file=out)
    for k in lost:
        print(f"comma cut lost: {k}, whose sentence changed", file=out)
    return 0


def read_ledger(text):
    rows = [json.loads(line) for line in text.splitlines() if line.strip()]
    return rows[0], rows[1:]


def compare(head, pcs, ledger_text):
    """Differences between a ledger and the pieces of its source, one line each, by key."""
    old_head, entries = read_ledger(ledger_text)
    diffs = []
    for field in ("source", "file", "pin", "settings", "splitter"):
        if old_head.get(field) != head[field]:
            diffs.append(f"ledger {field} {old_head.get(field)!r}, source {head[field]!r}")
    seen = set()
    for e in entries:
        if e["id"] in seen:
            diffs.append(f"{e['id']}: an entry written twice")
        seen.add(e["id"])
    # An entry changed upstream records a piece of an earlier pin (#33): it holds no place in the source's order.
    order = [p.key for p in pcs if p.key in seen]
    listed = [e["id"] for e in entries if e["id"] in set(order)]
    first = next((a for a, b in zip(listed, order) if a != b), None)
    if first and len(listed) == len(order):
        diffs.append(f"{first}: entries out of the source's order from here")
    by_id = {e["id"]: e for e in entries}
    for p in pcs:
        e = by_id.pop(p.key, None)
        if e is None:
            diffs.append(f"{p.key}: a piece with no entry")
        elif e["hash"] != p.hash:
            diffs.append(f"{p.key}: hash {e['hash']} in the ledger, {p.hash} in the source")
        elif len(e["kinds"]) != len(p.quotes):
            diffs.append(f"{p.key}: {len(e['kinds'])} quote kinds for {len(p.quotes)} quotes")
    diffs += [f"{k}: an entry with no piece" for k, e in by_id.items() if e.get("outcome") != UPSTREAM]
    return diffs


# ---- Reading a source at its pin, and the commands (0c) ------------------------

def clean_env():
    """This process's environment without git's repository variables (githooks(5))."""
    r = subprocess.run(["git", "rev-parse", "--local-env-vars"], capture_output=True, text=True, timeout=30)
    if r.returncode:
        raise SplitError(0, f"git cannot list its variables: {r.stderr.strip()}")
    names = r.stdout.split()
    return {k: v for k, v in os.environ.items() if k not in names}


def read_source(clone, pin, file):
    """The source's text at its pin. A source kept in several files (#33) names them as a list in
    SOURCES and its ledger's header: their texts are read in that order, a blank line between."""
    if isinstance(file, (list, tuple)):
        return "\n\n".join(read_source(clone, pin, f).rstrip("\n") for f in file) + "\n"
    if "#" in file:
        # `<file>#<heading>`: the file from its level-2 heading of that text on.
        name, heading = file.split("#", 1)
        lines = read_source(clone, pin, name).split("\n")
        at = next((i for i, line in enumerate(lines) if line.rstrip() == "## " + heading), None)
        if at is None:
            raise SplitError(0, f"{name} at {pin} has no heading \"## {heading}\"")
        return "\n".join(lines[at:])
    r = subprocess.run(["git", "-C", clone, "show", f"{pin}:{file}"], capture_output=True,
                       text=True, encoding="utf-8", timeout=60, env=clean_env())
    if r.returncode:
        raise SplitError(0, f"cannot read {file} at {pin} in {clone}: {r.stderr.strip()}")
    return r.stdout


def load(name, root=ROOT, more_cuts=None):
    """The source's pieces at its pin, with the comma cuts its ledger names (and `more_cuts`)."""
    with open(os.path.join(root, SETTINGS), encoding="utf-8") as f:
        clone = json.load(f)["sources"][name]
    src = SOURCES[name]
    path = os.path.join(root, LEDGER_DIR, f"{name}.jsonl")
    cuts, entries = {}, None
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            head, entries = read_ledger(f.read())
        cuts = dict(head.get("cuts", {}))
    for key, offsets in (more_cuts or {}).items():
        cuts[key] = sorted(set(cuts.get(key, [])) | set(offsets))
    blocks = parse(read_source(clone, src["pin"], src["file"]))
    return pieces(src["key"], blocks, cuts), path, cuts, entries, blocks


# ---- The mapping table (#3, commit 3n): docs/sources.md, written from the ledgers -----

MAPPING = "docs/sources.md"
CORE = "WORKFLOW.md"
BACKGROUNDS = "WORKFLOW-BACKGROUND.md"
# The folder the two are in (#64). The ledgers name them bare, as a reading covers its target's name.
CORE_FOLDER = "plugin/core/"


def on_disk(path):
    """Where the tree holds a file a ledger's target names."""
    return CORE_FOLDER + path if path in (CORE, BACKGROUNDS) else path


DEFINES = re.compile(r'- <a id="((?:rule|setting|adapter)\.[a-z0-9]+)"></a>\*\*')
COUNTED = ("kept", "reworded", "made general", "converted", "merged")
TOTALS = COUNTED + ("held for a project", "dropped", "pending")
DRAFT_COUNTED = ("held for a project",) + COUNTED
KINDS = ("heading", "paragraph", "background")
# A core rule with no source piece, and where it was written from.
NO_SOURCE = {"rule.keys": "written from #3's comment \"Keys for rules and references\""}


# A section of the core has a name before its title (#98): `## 1. loop.start - Start`. A target, a kept heading and the
# mapping go by its step and title, as the sources and the backgrounds file write it.
SECTION_NAME = re.compile(r"^((?:\w+\. )?)loop\.[a-z]+ - ")


def titled(heading):
    """A heading's text without its section's name: "1. Start" of "1. loop.start - Start"."""
    return SECTION_NAME.sub(r"\1", heading)


def _layout(core, backgrounds=""):
    """The core's places in its order: the groups of the steps, each [(target, label)], and the
    settings and adapters. A definition counts only at the start of a line, outside fenced code.
    Each step's "Where these come from" is read from the backgrounds file (#27), after its rules, and
    that file's opening is a place before the steps; a section left in the core still counts there."""
    groups = [("Before the steps", [(CORE + "#", "The opening"), (CORE + "#The loop", "The loop")])]
    if backgrounds:
        groups[0][1].append((BACKGROUNDS + "#", "The backgrounds' opening"))
    settings, step, fence = [], None, False
    for line in core.splitlines():
        if line.startswith("```"):
            fence = not fence
        if fence:
            continue
        if line.startswith("## "):
            step = titled(line[3:].strip())
            if step not in ("The loop", "Settings and adapters"):
                groups.append((step, [(f"{CORE}#{step}", "Its heading")]))
        elif line.strip() == "### Where these come from" and groups[-1][0] == step:
            groups[-1][1].append((f"{CORE}#{step} / Where these come from", "Where these come from"))
        elif DEFINES.match(line):
            key = DEFINES.match(line).group(1)
            if step == "Settings and adapters":
                settings.append(key)
            elif groups[-1][0] == step:
                groups[-1][1].append((key, key))
    step, fence, named = None, False, dict(groups)
    for line in backgrounds.splitlines():
        if line.startswith("```"):
            fence = not fence
        if fence:
            continue
        if line.startswith("## "):
            step = line[3:].strip()
        elif line.strip() == "### Where these come from" and step in named:
            named[step].append((f"{BACKGROUNDS}#{step} / Where these come from", "Where these come from"))
    return groups, settings


def _origin(key):
    """The source place a piece came from: a source rule, or a step's part and its kind."""
    m = re.match(r"(\w+)\.rule\.(\w+)\.(\d+)\.", key)
    if m:
        return f"{m.group(1)}.rule.{m.group(2)}.{m.group(3)}", None
    m = re.match(r"(\w+\.step\.\w+)\.(heading|paragraph|background)\.", key)
    if m:
        return m.group(1), m.group(2)
    return ".".join(key.split(".")[:2]), None


def _natural(name):
    order = [s["key"] for s in SOURCES.values()]
    src = name.split(".")[0]
    parts = [(0, int(p), "") if p.isdigit() else (1, 0, p) for p in name.split(".")[1:]]
    return (order.index(src) if src in order else len(order), parts)


def _from(entries):
    places = {}
    for e in entries:
        place, kind = _origin(e["id"])
        places.setdefault(place, set())
        if kind:
            places[place].add(kind)
    return "; ".join(f"`{p}`" + (": " + ", ".join(k + "s" if k != "heading" else k for k in KINDS if k in kinds)
                                 if kinds else "")
                     for p, kinds in sorted(places.items(), key=lambda i: _natural(i[0])))


def rows(ledgers, core, backgrounds=""):
    """The mapping's rows: `ledgers` maps a source's name to its entries, `core` is the core's text
    and `backgrounds` its backgrounds file's.
    Each piece is counted by its own outcome where its line of descent ends: a merged piece where
    the piece it merged into went. A made-general piece counts under its target and again under its
    detail. A place of the core with no piece still has its row; a target the core does not lay out
    is listed among the others, so no piece goes uncounted."""
    # A line changed upstream (#33) has no place in the core: it is listed apart, by the pin it was cut at.
    upstream = sorted((e for es in ledgers.values() for e in es if e.get("outcome") == UPSTREAM), key=lambda e: e["id"])
    ledgers = {n: [e for e in es if e.get("outcome") != UPSTREAM] for n, es in ledgers.items()}
    by_id = {e["id"]: e for es in ledgers.values() for e in es}

    def end(e):
        seen = set()
        while e.get("outcome") == "merged" and e.get("target") in by_id and e["id"] not in seen:
            seen.add(e["id"])
            e = by_id[e["target"]]
        return e

    at, into, dropped = {}, {}, []
    for e in by_id.values():
        if e.get("outcome") == "dropped":
            dropped.append(e)
        elif e.get("outcome") != "pending":
            at.setdefault(end(e).get("target"), []).append(e)
            if e.get("outcome") == "made general" and e.get("detail"):
                into.setdefault(e["detail"], []).append(e)

    def row(label, link, es, note=None):
        counts = {o: sum(1 for e in es if e.get("outcome") == o) for o in TOTALS}
        return (label, link, _from(es) or note or "No source piece", counts)

    groups, settings = _layout(core, backgrounds)
    placed = set()
    steps = []
    for name, places in groups:
        out = []
        for target, label in places:
            placed.add(target)
            link = f"../{on_disk(CORE)}#{target}" if target == label else None
            out.append(row(label, link, at.get(target, []), NO_SOURCE.get(target)))
        steps.append((name, out))
    sets = [row(k, f"../{on_disk(CORE)}#{k}", into.get(k, [])) for k in settings]
    placed.update(settings)
    drafts = {}
    for where, table, outcomes in ((at, "target", None), (into, "detail", ("made general",))):
        for target, es in where.items():
            if not (target or "").startswith("drafts/"):
                continue
            path, _, anchor = target.partition("#")
            mine = [e for e in es if outcomes is None or e.get("outcome") in outcomes]
            drafts.setdefault(path, {}).setdefault(anchor, []).extend(mine)
            placed.add(target)
    draft_rows = [(path, [row(a, f"../{path}#{a}" if a.startswith("localrule.") else None, es)
                          for a, es in sorted(anchors.items(), key=lambda i: _natural("x." + i[0]))])
                  for path, anchors in sorted(drafts.items())]
    other = [row(str(t), None, es) for t, es in sorted(at.items(), key=lambda i: str(i[0])) if t not in placed]
    totals = [(name, SOURCES[name]["pin"], len(es), {o: sum(1 for e in es if e.get("outcome") == o) for o in TOTALS})
              for name, es in ledgers.items()]
    return {"totals": totals, "steps": steps, "settings": sets, "drafts": draft_rows,
            "dropped": sorted(dropped, key=lambda e: _natural(e["id"])), "other": other, "upstream": upstream}


def _cell(text):
    return " ".join(str(text).split()).replace("|", "\\|")


def _table(head, lines):
    return ["| " + " | ".join(head) + " |", "|" + " --- |" * len(head)] + \
           ["| " + " | ".join(_cell(c) for c in line) + " |" for line in lines]


def _named(label, link):
    return f"[{label}]({link})" if link else label


def render(table):
    """docs/sources.md from rows()."""
    cap = [o[0].upper() + o[1:] for o in COUNTED]
    out = ["# Where the core's rules come from", "",
           "Generated by `python3 tools/retention/split.py mapping` from the retention ledgers in "
           "`tools/retention/ledger/`, and never edited by hand: the retention check fails when this file "
           "differs from what that command writes.", "",
           "A piece is a sentence of a source workflow, or a clause of a rule cut at a comma. Each row counts "
           "the pieces that went to one place, by their outcome. A merged piece is counted where the piece it "
           "merged into went. A piece made general is counted under its core rule, and again under the "
           "setting, adapter or draft rule that took the project's detail.", ""]
    out += _table(["Source", "Pin", "Pieces"] + [o[0].upper() + o[1:] for o in TOTALS],
                  [(f"{n}'s WORKFLOW.md", f"`{pin}`", total, *(c[o] for o in TOTALS))
                   for n, pin, total, c in table["totals"]])
    out += ["", "## The core", ""]
    for name, lines in table["steps"]:
        out += [f"### {name}", ""]
        out += _table(["Place", "From"] + cap, [(_named(l, k), f, *(c[o] for o in COUNTED)) for l, k, f, c in lines])
        out.append("")
    out += ["## Settings and adapters", ""]
    out += _table(["Setting or adapter", "Made general into it", "From"],
                  [(_named(l, k), c["made general"], f) for l, k, f, c in table["settings"]])
    out += ["", "## The drafts", ""]
    for path, lines in table["drafts"]:
        out += [f"### `{path}`", ""]
        out += _table(["Place", "From"] + [o[0].upper() + o[1:] for o in DRAFT_COUNTED],
                      [(_named(l, k), f, *(c[o] for o in DRAFT_COUNTED)) for l, k, f, c in lines])
        out.append("")
    out += ["## Not taken", ""]
    if table["dropped"]:
        out += _table(["Piece", "Why"], [(f"`{e['id']}`", e.get("why") or "") for e in table["dropped"]])
    else:
        pending = sum(c["pending"] for _, _, _, c in table["totals"])
        out.append(f"None dropped. Still pending: {pending}." if pending
                   else "None: every piece of both sources has a place above.")
    if table.get("upstream"):
        out += ["", "## Changed upstream", "",
                "A line the source no longer holds, kept with the decision it held at the pin it was cut at."]
        out.append("")
        out += _table(["Piece", "Pin", "Outcome there", "Target"],
                      [(f"`{e['id']}`", f"`{(e.get('was') or {}).get('pin')}`", (e.get("was") or {}).get("outcome"),
                        e.get("target") or "") for e in table["upstream"]])
    if table["other"]:
        out += ["", "## Other targets", ""]
        out += _table(["Target", "From"] + cap, [(l, f, *(c[o] for o in COUNTED)) for l, k, f, c in table["other"]])
    return "\n".join(out) + "\n"


def mapping(root):
    """Write docs/sources.md from the ledgers, the core and its backgrounds on disk; its path relative to root."""
    ledgers = {}
    for name in SOURCES:
        with open(os.path.join(root, LEDGER_DIR, f"{name}.jsonl"), encoding="utf-8") as f:
            ledgers[name] = read_ledger(f.read())[1]
    with open(os.path.join(root, on_disk(CORE)), encoding="utf-8") as f:
        core = f.read()
    backgrounds = ""
    if os.path.exists(os.path.join(root, on_disk(BACKGROUNDS))):
        with open(os.path.join(root, on_disk(BACKGROUNDS)), encoding="utf-8") as f:
            backgrounds = f.read()
    path = os.path.join(root, MAPPING)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(render(rows(ledgers, core, backgrounds)))
    return MAPPING


def main(argv, root=ROOT, out=sys.stdout):
    cmd, args = (argv[0], argv[1:]) if argv else ("", [])
    try:
        return _command(cmd, args, root, out)
    except (SplitError, OSError, ValueError, KeyError) as e:
        print(f"split.py {cmd}: {e}", file=sys.stderr)
        return 1


def _command(cmd, args, root, out):
    if cmd == "show" and len(args) == 1:
        name = next((n for n, s in SOURCES.items() if args[0].startswith(s["key"] + ".")), None)
        found = [p for p in load(name, root)[0] if p.key == args[0]] if name else []
        if not found:
            print(f"no piece {args[0]}", file=sys.stderr)
            return 1
        print(found[0].text, file=out)
        return 0
    if cmd == "write" and len(args) in (1, 3) and args[0] in SOURCES and (len(args) == 1 or args[1] == "--cuts"):
        more = {}
        if len(args) == 3:
            with open(args[2], encoding="utf-8") as f:
                more = json.load(f)
        pcs, path, cuts, entries, _ = load(args[0], root, more)
        rel = os.path.relpath(path, root)
        if entries and any(e.get("outcome") != "pending" for e in entries):
            print(f"{rel} has outcomes; it is no longer written again", file=sys.stderr)
            return 1
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(write_ledger(header(args[0], cuts), pcs, entries))
        print(f"{len(pcs)} pieces written to {rel}", file=out)
        return 0
    if cmd == "compare" and len(args) == 1 and args[0] in SOURCES:
        pcs, path, cuts, entries, _ = load(args[0], root)
        if entries is None:
            print(f"no ledger at {os.path.relpath(path, root)}", file=sys.stderr)
            return 1
        with open(path, encoding="utf-8") as f:
            diffs = compare(header(args[0], cuts), pcs, f.read())
        for d in diffs:
            print(d, file=out)
        return 1 if diffs else 0
    if cmd == "report" and not args:
        lines = ["# Retention report", ""]
        for name in SOURCES:
            pcs, _, _, entries, blocks = load(name, root)
            by_id = {e["id"]: e for e in entries or []}
            commas = {key: comma_offsets(s) for key, s in rule_sentences(SOURCES[name]["key"], blocks)}
            lines += [f"## {name}", ""]
            for p in pcs:
                e = by_id.get(p.key, {})
                kinds = e.get("kinds") or ["?"] * len(p.quotes)
                lines.append(f"- `{p.key}` (line {p.line}, {e.get('outcome', 'no entry')}"
                             f"{', ' + e['target'] if e.get('target') else ''}"
                             f"{', flags ' + ' '.join(p.flags) if p.flags else ''}"
                             f"{', quotes ' + ' '.join(kinds) if p.quotes else ''}): {p.text}")
                sentence = p.key.split(".c")[0]
                if commas.get(sentence) and not p.key.endswith(tuple(f".c{n}" for n in range(2, 99))):
                    lines.append(f"  - commas in `{sentence}` at {', '.join(map(str, commas[sentence]))}")
            lines.append("")
        path = os.path.join(root, REPORT)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        print(f"report written to {REPORT}", file=out)
        return 0
    if cmd == "repin" and len(args) == 1 and args[0] in SOURCES:
        return repin(args[0], root, out)
    if cmd == "mapping" and not args:
        print(f"mapping written to {mapping(root)}", file=out)
        return 0
    print("usage: split.py show <key> | write <source> [--cuts <file>] | compare <source> | repin <source> | report | mapping",
          file=sys.stderr)
    return 2

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
