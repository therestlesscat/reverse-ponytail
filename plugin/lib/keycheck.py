"""The key check's functions (#24): the keys a document defines and names, and what fails. Moved
from tools/keys/check.py, which keeps this repository's file set and reads through them."""

import posixpath
import re
from collections import namedtuple

PREFIX = r"(?:rule|localrule|setting|adapter)\."
# A definition opens a bullet, as split.py's keyed rule does; an anchor of a key anywhere else fails.
DEFINITION = re.compile(rf'^- <a id="({PREFIX}[^"]*)"></a>(?:\*\*([^*\n]*?):\*\*)?')
ANCHOR = re.compile(rf'<a id="({PREFIX}[^"]*)"></a>')
# A link to a key: [text](<path>#<key>), the target in angle brackets or not, with an optional title.
LINK = re.compile(rf'\]\(<?([^)\s#<>]*)#({PREFIX}[^)\s>]*)>?(?:\s+"[^"]*")?\)')
SPAN = re.compile(r"(`+)(.+?)\1")
KEY = re.compile(rf"^{PREFIX}[a-z0-9][a-z0-9.-]*$")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
FORM = re.compile(r"^(?:(?:rule|setting|adapter)\.[a-z0-9]+|localrule\.(\d+)\.[a-z0-9]+)$")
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
    """A key as the check counts it: a local rule's key is its file's own."""
    return (d.path, d.key) if d.key.startswith("localrule.") else d.key


def definitions(path, text):
    """Each key `text` defines: its anchor, the bold key beside it (None if there is none), its line.
    An anchor of a key that does not open a bullet is a definition whose bold key is "(not a bullet)"."""
    out = []
    for n, line in lines(text):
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
            if d.bold == "(not a bullet)":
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
        if ident not in seen:
            out.append((d.path, d.line, f"{d.key}, defined before, is no longer defined: retire it in place"))
    return sorted(out)
