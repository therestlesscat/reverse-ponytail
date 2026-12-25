"""The key check (#3, commit 3d): every key a document of the core defines or names holds together.

    python3 tools/keys/check.py [--staged | --commit <sha>]

It reads the core's files, as the working tree, the index or a commit holds them, through the
reader in plugin/lib/: LOOP.md, WORKFLOW.md, WORKFLOW-BACKGROUND.md and CHANGES.md in plugin/core/, docs/*.md,
drafts/*/WORKFLOW.md, .reverse-ponytail/WORKFLOW.md and .reverse-ponytail/WORKFLOW-BACKGROUND.md -
nothing under tools/, and nothing else under plugin/ - and skips fenced
code, where example keys are written, and a fence may be indented. It fails, naming the file and
line, when:

    1. a definition's anchor and its bold key differ, or an anchor of a key does not open a bullet;
    2. a rule., setting. or adapter. key is defined more than once in those files, or a localrule.
       key more than once in one file: a local rule's key is its file's own;
    3. a reference does not reach a definition: a link #<key> in the same file, a link <path>#<key>
       in the file that path names, relative to the linking file, or a key written as a code span of
       its own anywhere in those files. Links inside code spans, links to other sites and keys
       written with placeholders (`rule.<name>`) are not references;
    4. a key other than a local rule's, defined in the tree compared with - HEAD, or a commit's first
       parent - is no longer defined: a core rule is retired in place, so its key is never used again;
       a local rule may be deleted (#39);
    5. a key's form is wrong: lower-case parts joined by dots, its name with no dots or hyphens;
    6. a local rule's number is used twice in one file;
    7. CHANGES.md breaks its line form (#5): under a version after 0.1.0, a line that starts with
       Added, Changed, Retired or Background, bare or as a bullet, has no rule., setting. or adapter.
       key as its first link, or the version has no such line at all. Only such lines are read: a
       paragraph above them stays free text. The session-start update check reads these lines.
    8. a backgrounds file (#27) breaks its form: a background. anchor is not alone on its line above
       a step heading, or the file defines a rule., setting. or adapter. key;
    9. a rule's pointer, its closing "Background: [step N](WORKFLOW-BACKGROUND.md#background.<step>).",
       does not name exactly the step sections of the backgrounds file beside it whose "*Backs*" lines
       or bullet titles name the rule, or a rule those sections back has no pointer;
   10. a rule, setting or adapter whose line in WORKFLOW.md was added, changed or taken out since the
       tree compared with is not the first key, as a link, of an Added, Changed or Retired line of
       CHANGES.md under the core's version, or that version is not raised (#33). A line whose only
       change is its closing pointer may instead be named, as a link or a code span, anywhere in any
       of those lines or a Background line: the session-start update check reads only the first key
       of each Added, Changed and Retired line;
   11. LOOP.md, the part of the core every session loads, and WORKFLOW.md disagree, or LOOP.md is over
       its size limit (#94, loop_failures).

Keys of the sources (mm., ar.) and of issues (issue1.decision.15) are not checked: they are defined
elsewhere. A definition is read by its own pattern, not split.py's, as split.py reads a rule only
when its anchor and bold key agree. --commit with no such commit, or a git that cannot list the
index, exits 2.
"""

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RETENTION = os.path.join(os.path.dirname(HERE), "retention")
sys.path.insert(0, RETENTION)
import split  # noqa: E402

# The reader and the key check's functions (#24); no bytecode cache in the plugin's folder.
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "plugin", "lib"))
from reader import Tree  # noqa: E402
from keycheck import (  # noqa: E402, F401
    PREFIX, DEFINITION, ANCHOR, LINK, SPAN, KEY, FENCE, FORM, GLOBAL, URL,
    Definition, Reference, lines, identity, definitions, references, resolve, failures,
    backed, pointer_failures, POINTER,
)

FILES = re.compile(r"^(plugin/core/(?:LOOP|WORKFLOW|WORKFLOW-BACKGROUND|CHANGES)\.md|docs/[^/]+\.md|drafts/[^/]+/WORKFLOW\.md"
                   r"|\.reverse-ponytail/WORKFLOW\.md|\.reverse-ponytail/WORKFLOW-BACKGROUND\.md)$")


def files(tree):
    """{path: text} of the files the check reads, as `tree` holds them."""
    out = {}
    for path in sorted(tree.files()):
        if FILES.match(path):
            text = tree.read(path)
            if text is not None:
                out[path] = text
    return out


CORE = "plugin/core/WORKFLOW.md"
CHANGELOG = "plugin/core/CHANGES.md"
LOOP = "plugin/core/LOOP.md"
LOOP_LIMIT = 8192  # bytes: 8 KB, about a tenth of the core with room to grow (#94, #98)
SHORT = re.compile(r"^- \*\*(rule\.[a-z0-9.]+):\*\*", re.M)
STEP_ROW = re.compile(r"^\| \[(loop\.[a-z]+)\]\([^)]*\) \| [^|\s][^|]* \| [^|\s][^|]* \|$", re.M)
# A section of the core (#98): its anchor, then its heading with its name, `## 1. loop.start - Start`, or no step before the name.
SECTION = re.compile(r'^(?:<a id="([^"]*)"></a>\n)?## (?!The loop$)((?:\w+\. )?(?:(loop\.[a-z]+) - )?.+)$', re.M)
SECTION_LINK = re.compile(r"\[(loop\.[a-z]+)\]\(WORKFLOW\.md#\1\)")
HEADING = re.compile(r"^## ([0-9]+(?:\.[0-9]+)*)\b")
CHANGE = re.compile(r"^(?:- )?(Added|Changed|Retired|Background)\b")
FIRST_LINK = re.compile(r"^(?:- )?(?:Added|Changed|Retired|Background) \[((?:rule|setting|adapter)\.[a-z0-9.]+)\]\([^)]*#\1\)")


def version_tuple(v):
    """A version's numbers, padded to three, so 0.1 and 0.1.0 are one version."""
    parts = [int(x) for x in v.split(".")]
    return tuple(parts + [0] * (3 - len(parts)))


def changelog_failures(text):
    """[(line, what)] where CHANGES.md breaks its line form, for the versions after 0.1.0 (#5)."""
    out, version, start, lines_seen, fenced = [], None, 0, 0, False

    def close():
        if version and lines_seen == 0:
            out.append((start, f"version {version} has no Added, Changed, Retired or Background line"))

    for n, line in enumerate(text.split("\n"), 1):
        line = line.rstrip("\r")
        if FENCE.match(line):
            fenced = not fenced
            continue
        if fenced:
            continue
        m = HEADING.match(line)
        if m or line.startswith("## "):
            close()
            version, start, lines_seen = None, n, 0
            if m and version_tuple(m.group(1)) > (0, 1, 0):
                version = m.group(1)
            continue
        if version and CHANGE.match(line):
            lines_seen += 1
            if not FIRST_LINK.match(line):
                out.append((n, f"a {CHANGE.match(line).group(1)} line under {version} has no rule., setting. or "
                               "adapter. key as its first link, written [key](WORKFLOW.md#key)"))
    close()
    return out


def loop_failures(loop, core):
    """[(line, what)] where LOOP.md, the part of the core every session loads, and WORKFLOW.md disagree (#94):
    a rule given in short that WORKFLOW.md does not define or has retired, a line of
    its last part that gives no rule, a section it names by anything but a link that reaches it, a row
    that names none, a section there with no name, another's name, no anchor of its name or no whole row,
    a link of WORKFLOW.md to a section it does not have, or a file past LOOP_LIMIT."""
    out = []
    live = {m.group(1) for m in RULE_LINE.finditer(core) if "Retired in core" not in m.group(0)}
    at = lambda m: loop.count("\n", 0, m.start()) + 1
    out += [(at(m), f"{m.group(1)} is no live rule of WORKFLOW.md") for m in SHORT.finditer(loop) if m.group(1) not in live]
    moment = loop.partition("\n## At any moment\n")
    out += [(moment[0].count("\n") + 2 + n, "a line here is a rule in short: - **rule.<name>:** <its words>")
            for n, text in enumerate(moment[2].split("\n"), 1) if text.startswith("- ") and not SHORT.match(text)]
    rows = {m.group(1): at(m) for m in STEP_ROW.finditer(loop)}
    sections = SECTION.findall(core)
    names = [name for _, _, name in sections if name]
    for n, line in enumerate(loop.split("\n"), 1):
        rest = SECTION_LINK.sub(lambda m: "" if m.group(1) in names else m.group(0), line)
        out += [(n, f"{said} is no link to a section of WORKFLOW.md") for said in re.findall(r"\S*\bloop\.[a-z]\S*", rest)]
        if re.match(r"\| (?!Section \||-)", line) and "loop." not in line:
            out.append((n, "a row here names no section: | [loop.<name>](WORKFLOW.md#loop.<name>) | <when> | <end> |"))
    out += [(1, f"WORKFLOW.md links to #{to}, which no section of it has") for to in re.findall(r"\]\(#(loop\.[^)]*)\)", core) if to not in names]
    out += [(1, f"WORKFLOW.md has two sections named {name}") for name in sorted(set(names)) if names.count(name) > 1]
    out += [(1, f"WORKFLOW.md's section ## {h} has no name: ## <step>. loop.<name> - <title>") for _, h, name in sections if not name]
    out += [(1, f'WORKFLOW.md\'s section {name} has no <a id="{name}"></a> on the line above its heading')
            for anchor, _, name in sections if name and anchor != name]
    out += [(1, f"WORKFLOW.md's section {name} is not in the table of steps") for name in names if name not in rows]
    size = len(loop.encode("utf-8"))
    if size > LOOP_LIMIT:
        out.append((1, f"{size} bytes, over {LOOP_LIMIT}: every session loads this file, so a step's rules stay in WORKFLOW.md"))
    return sorted(out)


RULE_LINE = re.compile(r'^- <a id="((?:rule|setting|adapter)\.[a-z0-9.]+)"></a>.*$', re.M)
VERSION_LINE = re.compile(r"^<!-- reverse-ponytail core ([0-9.]+) -->")
NAMED = re.compile(r"\[((?:rule|setting|adapter)\.[a-z0-9.]+)\]\(|`((?:rule|setting|adapter)\.[a-z0-9.]+)`")


def unlogged(core, changes, base_core):
    """[(file, line, what)] (#33): each rule, setting or adapter whose line in the core was added,
    changed or taken out since `base_core` is the first key of an Added, Changed or Retired line of
    CHANGES.md under the core's version, which is raised. A line whose only change is its closing
    pointer may be named anywhere in such a line or a Background line, as a link or a code span: a
    pointer changes nothing a rule says, and the update check reads only those lines' first keys."""
    if base_core is None:
        return []
    now = {m.group(1): m.group(0) for m in RULE_LINE.finditer(core)}
    before = {m.group(1): m.group(0) for m in RULE_LINE.finditer(base_core)}
    touched = sorted(k for k in set(now) | set(before) if now.get(k) != before.get(k))
    # A rule whose words changed, not only its pointer, needs a line the update check reads.
    said = {k for k in touched if k not in now or k not in before
            or POINTER.sub("", now[k]) != POINTER.sub("", before[k])}
    if not touched:
        return []
    version = VERSION_LINE.match(core)
    if version is None or version.group(0) == (VERSION_LINE.match(base_core) or version).group(0):
        return [(CORE, 1, f"{', '.join(touched)} changed, and the core's version is not raised")]
    # Under the core's version, or any after the base's: a tree several commits on holds several sections.
    low = VERSION_LINE.match(base_core)
    low, high = version_tuple(low.group(1)) if low else (0, 0, 0), version_tuple(version.group(1))
    named, listed, inside, fenced = set(), set(), False, False
    for line in (changes or "").split("\n"):
        if FENCE.match(line):
            fenced = not fenced
        if fenced:
            continue
        m = HEADING.match(line)
        if m or line.startswith("## "):
            inside = bool(m) and low < version_tuple(m.group(1)) <= high
        elif inside and CHANGE.match(line):
            keys = {a or b for a, b in NAMED.findall(line)}
            named |= keys
            first = FIRST_LINK.match(line)
            if first and CHANGE.match(line).group(1) != "Background":
                listed.add(first.group(1))  # the update check reads a line's first key alone (load.changed_keys)
    out = []
    for k in touched:
        if k not in named:
            out.append((CHANGELOG, 1, f"{k} changed in the core, and no line under {version.group(1)} names it"))
        elif k in said and k not in listed:
            out.append((CHANGELOG, 1, f"{k}'s words changed in the core, and no Added, Changed or Retired line "
                                      f"under {version.group(1)} has it as its first key, which is all a session's "
                                      "start reads"))
    return out


def keys_in(tree):
    """{identity: Definition} of every key `tree`'s files define; {} with no tree."""
    if tree is None:
        return {}
    return {identity(d): d for path, text in files(tree).items() for d in definitions(path, text)}


def main(argv, root=split.ROOT):
    if argv[:1] == ["--staged"]:
        tree = Tree(root, "staged")
    elif argv[:1] == ["--commit"] and len(argv) == 2:
        tree = Tree(root, "commit", argv[1])
    elif not argv:
        tree = Tree(root, "work")
    else:
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    if tree.git("rev-parse", "--verify", "-q", (tree.sha or "HEAD") + "^{commit}") is None and tree.mode == "commit":
        print(f"key check: {tree.sha} is no commit", file=sys.stderr)
        return 2
    if tree.git("ls-files") is None:
        print("key check: git could not list the index", file=sys.stderr)
        return 2
    texts = files(tree)
    found = failures(texts, keys_in(tree.base())) + pointer_failures(texts)
    if CHANGELOG in texts:
        found += [(CHANGELOG, n, what) for n, what in changelog_failures(texts[CHANGELOG])]
    if LOOP in texts and CORE in texts:
        found += [(LOOP, n, what) for n, what in loop_failures(texts[LOOP], texts[CORE])]
    base = tree.base()
    if CORE in texts and base is not None:
        found += unlogged(texts[CORE], texts.get(CHANGELOG), base.read(CORE))
    for path, line, what in found:
        print(f"{path}:{line}: {what}")
    keys = sum(len(definitions(p, t)) for p, t in texts.items())
    print(f"key check: {len(texts)} files, {keys} keys, {len(found)} failures", file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
