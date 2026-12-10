"""The key check's functions (#24): the keys a document defines and names, and what fails. Moved
from tools/keys/check.py, which keeps this repository's file set and reads through them."""

import posixpath
import re
from collections import namedtuple

PREFIX = r"(?:rule|localrule|setting|adapter|background)\."
# A definition opens a bullet, as split.py's keyed rule does; an anchor of a key anywhere else fails.
DEFINITION = re.compile(rf'^- <a id="({PREFIX}[^"]*)"></a>(?:\*\*([^*\n]*?):\*\*)?')
ANCHOR = re.compile(rf'<a id="({PREFIX}[^"]*)"></a>')
# A step's backgrounds (#27) are named by an anchor alone on its line, the step's heading below it.
BG_ANCHOR = re.compile(r'^<a id="(background\.[^"]*)"></a>\s*$')
BACKGROUNDS = "WORKFLOW-BACKGROUND.md"
# A link to a key: [text](<path>#<key>), the target in angle brackets or not, with an optional title.
LINK = re.compile(rf'\]\(<?([^)\s#<>]*)#({PREFIX}[^)\s>]*)>?(?:\s+"[^"]*")?\)')
SPAN = re.compile(r"(`+)(.+?)\1")
KEY = re.compile(rf"^{PREFIX}[a-z0-9][a-z0-9.-]*$")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
FORM = re.compile(r"^(?:(?:rule|setting|adapter|background)\.[a-z0-9]+|localrule\.(\d+)\.[a-z0-9]+)$")
GLOBAL = ("rule.", "setting.", "adapter.")
URL = re.compile(r"^[a-z][a-z0-9+.-]*:")

Definition = namedtuple("Definition", "key bold path line")
Reference = namedtuple("Reference", "key target path line")


def lines(text):
    """(line number, line) of each line outside fenced code. A fence closes on a line of the same
    character, at least as long, with nothing after it; a fence may be indented, as in a list."""
    fence = None
    for n, line in enumerate(text.split("\n"), 1):
        m = FENCE.match(line)
        if m and fence is None:
            fence = m.group(1)
            continue
        if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not m.group(2).strip():
            fence = None
            continue
        if fence is None:
            yield n, line


def identity(d):
    """A key as the check counts it: a local rule's key, and a backgrounds file's anchor, is its file's own."""
    return (d.path, d.key) if d.key.startswith(("localrule.", "background.")) else d.key


def definitions(path, text):
    """Each key `text` defines: its anchor, the bold key beside it (None if there is none), its line.
    An anchor of a key that does not open a bullet is a definition whose bold key is "(not a bullet)".
    A background anchor alone on its line is one whose bold key is "(heading)" when the next line with
    text is a "## " heading, and "(no heading)" when it is not."""
    out, numbered = [], list(lines(text))
    for i, (n, line) in enumerate(numbered):
        b = BG_ANCHOR.match(line)
        if b:
            below = next((later for _, later in numbered[i + 1:] if later.strip()), "")
            out.append(Definition(b.group(1), "(heading)" if below.startswith("## ") else "(no heading)", path, n))
            continue
        m = DEFINITION.match(line)
        if m:
            out.append(Definition(m.group(1), m.group(2), path, n))
        plain = SPAN.sub("", line)
        for a in ANCHOR.finditer(plain):
            if not (m and a.start() == 2 and a.group(1) == m.group(1)):
                out.append(Definition(a.group(1), "(not a bullet)", path, n))
    return out


def references(path, text):
    """Each link to a key, with the path it names ("" for the same file), and each key written as a
    code span of its own. Links inside code spans and links to other sites are not read."""
    out = []
    for n, line in lines(text):
        for m in LINK.finditer(SPAN.sub("", line)):
            if not URL.match(m.group(1)):
                out.append(Reference(m.group(2), m.group(1), path, n))
        for m in SPAN.finditer(line):
            if KEY.match(m.group(2).strip()):
                out.append(Reference(m.group(2).strip(), None, path, n))
    return out


def resolve(ref, defs):
    """The definition `ref` reaches, or None. `defs` is {path: {key: Definition}}."""
    if ref.target is None:
        return next((d[ref.key] for d in defs.values() if ref.key in d), None)
    path = ref.path if ref.target == "" else posixpath.normpath(posixpath.join(posixpath.dirname(ref.path), ref.target))
    return defs.get(path, {}).get(ref.key)


def failures(texts, before):
    """[(path, line, what)] for `texts` ({path: text}), against the keys defined `before`
    ({identity: Definition}, as keys_in gives them)."""
    out, defs, seen = [], {}, {}
    for path, text in texts.items():
        mine, numbers = {}, {}
        for d in definitions(path, text):
            if d.key.startswith("background."):
                if d.bold != "(heading)":
                    out.append((path, d.line, f"anchor {d.key} is not alone on its line above a step heading: "
                                              "a background anchor is `<a id=...>` on a line of its own, the heading below it"))
            elif posixpath.basename(path) == BACKGROUNDS:
                out.append((path, d.line, f"{d.key} is defined in a backgrounds file, which defines no rule: "
                                          "a rule is defined in WORKFLOW.md"))
            elif d.bold == "(not a bullet)":
                out.append((path, d.line, f"anchor {d.key} does not open a bullet: a definition is `- <a id=...>`"))
            elif d.bold != d.key:
                out.append((path, d.line, f"anchor {d.key} and bold key {d.bold or '(none)'} differ"))
            m = FORM.match(d.key)
            if not m:
                out.append((path, d.line, f"{d.key}: not lower-case parts joined by dots, its name one word"))
            elif m.group(1):
                n = m.group(1)
                if n in numbers and numbers[n] != d.key:
                    out.append((path, d.line, f"local rule number {n} used twice: {numbers[n]} and {d.key}"))
                numbers.setdefault(n, d.key)
            if d.key in mine:
                out.append((path, d.line, f"{d.key} defined twice in this file (line {mine[d.key].line})"))
            elif d.key.startswith(GLOBAL) and d.key in seen:
                other = seen[d.key]
                out.append((path, d.line, f"{d.key} also defined in {other.path} line {other.line}"))
            mine.setdefault(d.key, d)
            seen.setdefault(identity(d), d)
        defs[path] = mine
    for path, text in texts.items():
        for r in references(path, text):
            if resolve(r, defs) is None:
                where = "anywhere" if r.target is None else (r.target or "this file")
                out.append((path, r.line, f"{r.key} is not defined in {where}"))
    for ident, d in sorted(before.items(), key=lambda kv: (kv[1].path, kv[1].line)):
        if ident not in seen and not d.key.startswith("localrule."):  # a local rule may be deleted (#39)
            out.append((d.path, d.line, f"{d.key}, defined before, is no longer defined: retire it in place"))
    return sorted(out)


# ---- Pointers (#27): a rule ends with a link to the step sections that hold its backgrounds ----------

POINTER = re.compile(r"\s+Background: ((?:\[[^\]]+\]\(WORKFLOW-BACKGROUND\.md#background\.[a-z0-9]+\)(?:, )?)+)\.$")
POINTED = re.compile(r"\]\(WORKFLOW-BACKGROUND\.md#(background\.[a-z0-9]+)\)")
LABELLED = re.compile(r"\[([^\]]+)\]\(WORKFLOW-BACKGROUND\.md#(background\.[a-z0-9]+)\)")
BACKED = re.compile(r"\[((?:rule|localrule)\.[a-z0-9.]+)\]\(WORKFLOW\.md#\1\)")
TITLE = re.compile(r"^- \*\*(.*?)\*\*")


def backed(text):
    """{key: [anchor, ...]}: for each rule key, the step sections of a backgrounds file that back it, in
    the file's order. A section backs a key named in its "*Backs ...*" lines or in a bullet's bold title."""
    out, anchor, waiting = {}, None, None
    for _, line in lines(text):
        b = BG_ANCHOR.match(line)
        if b:
            waiting = b.group(1)
            continue
        if line.startswith("## "):
            anchor, waiting = waiting, None
            continue
        if anchor is None:
            continue
        title = TITLE.match(line)
        part = line if line.startswith("*Backs ") else (title.group(1) if title else "")
        for key in BACKED.findall(part):
            if anchor not in out.setdefault(key, []):
                out[key].append(anchor)
    return out


def labels(text):
    """{anchor: the label a pointer gives it}: "step <N>" for a step heading `## <N>. ...`, "the loop" for
    `## The loop`, read from the heading below each background anchor."""
    out, waiting = {}, None
    for _, line in lines(text):
        b = BG_ANCHOR.match(line)
        if b:
            waiting = b.group(1)
        elif line.startswith("## ") and waiting:
            m = re.match(r"^## (?:(\d+|A)\. |(The loop)$)", line)
            out[waiting] = ("step " + m.group(1)) if m and m.group(1) else ("the loop" if m else None)
            waiting = None
    return out


def pointer_failures(texts):
    """[(path, line, what)] where a rule's pointer and its backgrounds disagree: for each backgrounds
    file in `texts` beside a WORKFLOW.md there, every rule or local rule that file backs ends with a
    pointer naming exactly the sections that back it, in their order, and a rule it does not back has
    none."""
    out = []
    for path, bg in texts.items():
        core = posixpath.join(posixpath.dirname(path), "WORKFLOW.md")
        if posixpath.basename(path) != BACKGROUNDS or core not in texts:
            continue
        backs, named_as = backed(bg), labels(bg)
        for n, line in lines(texts[core]):
            m = DEFINITION.match(line)
            if not m or not m.group(1).startswith(("rule.", "localrule.")):
                continue
            key, p = m.group(1), POINTER.search(line)
            for label, anchor in (LABELLED.findall(p.group(1)) if p else []):
                if anchor in named_as and named_as[anchor] != label:
                    out.append((core, n, f"{key}'s pointer calls {anchor} [{label}], but that section is "
                                         f"[{named_as[anchor]}]"))
            named, want = (POINTED.findall(p.group(1)) if p else []), backs.get(key, [])
            if named == want:
                continue
            if not want:
                out.append((core, n, f"{key} has no background in {path}, so no pointer"))
            elif not named:
                out.append((core, n, f"{key} has no pointer to its backgrounds: end it with Background: "
                                     + ", ".join(want)))
            else:
                out.append((core, n, f"{key} points at {', '.join(named)}, but its backgrounds are in {', '.join(want)}"))
    return sorted(out)
