#!/usr/bin/env python3
"""The key check on a project (#24, part 4): every key the project's local workflow and its copy of
the core define or name holds together.

    check-keys                                in Claude Code, by its name
    sh <plugin>/bin/check-keys                in Codex
    powershell -NoProfile -ExecutionPolicy Bypass -File <plugin>/hooks/run.ps1 check-keys
                                              on Windows

Run in the project: its root is the top folder git finds there. It reads four files from the
working tree, tracked or not, as setup runs it before they are committed:
.reverse-ponytail/WORKFLOW.md, .reverse-ponytail/core/WORKFLOW.md,
.reverse-ponytail/core/WORKFLOW-BACKGROUND.md (#27) and .reverse-ponytail/core/CHANGES.md - nothing
of the project's own, and no adapter, as adapters hold no anchors. In reverse-ponytail itself, which
keeps no copy, the core's own WORKFLOW.md, WORKFLOW-BACKGROUND.md and CHANGES.md in plugin/core/ stand for
it (#64): there .reverse-ponytail/core/ is missing and plugin/core/WORKFLOW.md opens with the core's version line. A copy, where there is one, wins.

It checks the local workflow against the copy: of the six failures tools/keys/check.py names in
reverse-ponytail itself, it reports those in the local workflow, each with its file and line, the
keys it defined before read from HEAD, and in the local workflow's own backgrounds file,
.reverse-ponytail/WORKFLOW-BACKGROUND.md, read when there is one, where each local rule's pointer must also
name exactly the sections of that file that back it, as tools/keys/check.py asks of the core's rules. The copy's own text is checked in reverse-ponytail, where
the keys its examples name are defined. It also names each of the four files that is missing.
Exit 1 on a failure, 2 when git finds no project here or with any argument, 0 otherwise.
"""

import os
import subprocess
import sys

sys.dont_write_bytecode = True  # the plugin's folder is no place for a cache
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
from keycheck import definitions, failures, identity, pointer_failures  # noqa: E402
from reader import Tree  # noqa: E402

# The copy first: a key the local workflow defines again is named in the local workflow.
FILES = (".reverse-ponytail/core/WORKFLOW.md", ".reverse-ponytail/core/WORKFLOW-BACKGROUND.md",
         ".reverse-ponytail/core/CHANGES.md", ".reverse-ponytail/WORKFLOW.md")
LOCAL = FILES[-1]
# The core's own repository: its plugin/core/, which the local workflow links as ../plugin/core/WORKFLOW.md.
OWN = ("plugin/core/WORKFLOW.md", "plugin/core/WORKFLOW-BACKGROUND.md", "plugin/core/CHANGES.md", LOCAL)
# A local workflow may keep its own backgrounds beside it, as reverse-ponytail's does (#27): read when there.
LOCAL_BACKGROUNDS = ".reverse-ponytail/WORKFLOW-BACKGROUND.md"
MARK = "<!-- reverse-ponytail core "


def paths(root):
    """The four files: the copy's, or in the core's own repository those in its plugin/core/."""
    if os.path.exists(os.path.join(root, FILES[0])):
        return FILES
    try:
        with open(os.path.join(root, OWN[0]), encoding="utf-8-sig", errors="replace") as f:
            return OWN if f.readline().startswith(MARK) else FILES
    except OSError:
        return FILES


def files(root, names):
    """({path: text} of the files there are, [the files missing])."""
    out, missing = {}, []
    for path in names:
        try:
            with open(os.path.join(root, path), encoding="utf-8-sig", errors="replace") as f:
                out[path] = f.read()
        except OSError:
            missing.append(path)
    return out, missing


def before(root):
    """{identity: Definition} of the keys the local workflow defines at HEAD; {} with no commit.
    Only its own are read: a failure in the copy is not reported."""
    tree = Tree(root).base()
    text = tree.read(LOCAL) if tree else None
    return {identity(d): d for d in definitions(LOCAL, text)} if text is not None else {}


def check(root):
    """([(path, line, what)], the number of files read, the number of keys they define)."""
    names = paths(root)
    texts, missing = files(root, names)
    texts.update(files(root, (LOCAL_BACKGROUNDS,))[0])
    found = [(path, 0, "missing: setup writes it") for path in missing]
    found += [f for f in failures(texts, before(root)) if f[0] in (LOCAL, LOCAL_BACKGROUNDS)]
    # Each local rule's pointer against the local backgrounds file beside it (#27), when there is one.
    found += [f for f in pointer_failures(texts) if f[0] == LOCAL]
    return found, len(texts), sum(len(definitions(p, t)) for p, t in texts.items())


def main(argv):
    if argv:
        print((__doc__ or "").strip(), file=sys.stderr)
        return 2
    try:
        r = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"key check: git: {e}", file=sys.stderr)
        return 2
    if r.returncode:
        print(f"key check: no git project here: {r.stderr.strip()}", file=sys.stderr)
        return 2
    found, n, keys = check(r.stdout.strip())
    for path, line, what in found:
        print(f"{path}:{line}: {what}" if line else f"{path}: {what}")
    print(f"key check: {n} files, {keys} keys, {len(found)} failures", file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
