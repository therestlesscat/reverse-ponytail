"""The retention check (#2's plan, "The check"): every piece of both sources is accounted for.

    python3 tools/retention/check.py             the working tree, before a commit ask
    python3 tools/retention/check.py --staged    what is staged (the pre-commit hook)
    python3 tools/retention/check.py --commit X  commit X (the pre-push hook)

Exit 1 on any failure, 2 when a source or its pin is missing, 0 otherwise. A
failure is one line: the piece's key, its source line's key and what failed,
never the piece's text.
"""

import json
import os
import re
import subprocess
import sys

import split

OUTCOMES = ("pending", "kept", "reworded", "made general", "converted", "merged",
            "held for a project", "changed upstream", "dropped")
FINAL = ("kept", "reworded", "made general", "converted")
SETTINGS_LIST = ("WORKFLOW.md", "Settings and adapters")
NUMBERS = re.compile(r"\b(\d+|A)\.(\d+)\b")


class Tree:
    """The files of this repository as one mode sees them, and the tree it is compared with."""

    def __init__(self, root, mode="work", sha=None):
        self.root, self.mode, self.sha = root, mode, sha
        self._files = None

    def git(self, *args):
        # This repository's own calls keep git's variables: a temporary index is read as given.
        r = subprocess.run(["git", "-C", self.root, *args], capture_output=True, text=True,
                           encoding="utf-8", timeout=60)
        return r.stdout if r.returncode == 0 else None

    def files(self):
        if self._files is None:
            out = self.git("ls-tree", "-r", "--name-only", self.sha) if self.mode == "commit" else self.git("ls-files")
            self._files = set((out or "").splitlines())
        return self._files

    def read(self, path):
        if path not in self.files():
            return None
        if self.mode == "work":
            try:
                with open(os.path.join(self.root, path), encoding="utf-8") as f:
                    return f.read()
            except OSError:
                return None
        return self.git("show", f"{self.sha}:{path}" if self.mode == "commit" else f":{path}")

    def base(self):
        """The tree this one is compared with: HEAD, or the commit's first parent."""
        ref = f"{self.sha}^" if self.mode == "commit" else "HEAD"
        sha = self.git("rev-parse", "--verify", "-q", ref + "^{commit}")
        return Tree(self.root, "commit", sha.strip()) if sha else None


def _level(line):
    return len(line) - len(line.lstrip("#"))


class Targets:
    """The Markdown files of the tree, read as targets, and where each key and heading is."""

    def __init__(self, tree, fail):
        self.tree, self.fail, self.cache, self.cut = tree, fail, {}, {}

    def blocks(self, path):
        """(blocks, lines) of a file, or None; a file the parser stops on is a failure and holds nothing."""
        if path not in self.cache:
            text = self.tree.read(path)
            got = None
            if text is not None:
                try:
                    got = (split.parse(text, target=True), text.split("\n"))
                except split.SplitError as e:
                    self.fail(None, path, f"cannot be read as a target: {e}", None)
            self.cache[path] = got
        return self.cache[path]

    def markdown(self):
        return sorted(p for p in self.tree.files() if p.endswith(".md") and not p.startswith("tools/retention/"))

    def rule(self, key, paths=None):
        """[(path, line)] of each place a rule's anchor is written with this key, and the block of each."""
        found, anchor = [], re.compile(r'^(- )?<a id="' + re.escape(key) + r'"></a>')
        for path in paths or self.markdown():
            got = self.blocks(path)
            if not got:
                continue
            blocks, lines = got
            rules = {b.line: b for b in blocks if b.kind == "rule" and b.key == key}
            fenced = False
            for n, line in enumerate(lines, 1):
                if re.match(r"^ {0,3}(```|~~~)", line):
                    fenced = not fenced
                elif not fenced and anchor.match(line):
                    found.append((path, n, rules.get(n)))
        return found

    def sections(self, path):
        """{heading path: [(heading block, blocks under it)]} of one file; the title has no path."""
        got = self.blocks(path)
        if not got:
            return None
        blocks, lines = got
        out, stack = {}, []
        for i, b in enumerate(blocks):
            if b.kind != "heading":
                continue
            level = _level(lines[b.line - 1])
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, b.text))
            if level == 1:
                continue
            under = []
            for c in blocks[i + 1:]:
                if c.kind == "heading" and _level(lines[c.line - 1]) <= level:
                    break
                under.append(c)
            out.setdefault(" / ".join(t for lv, t in stack if lv > 1), []).append((b, under))
        return out

    def pieces(self, where, blocks):
        """The target's pieces, cut both at its own clauses and at every "; ", so a sentence kept
        from a background into a rule, or a rule's clause into a section, is found as it stands."""
        if where not in self.cut:
            body = [b for b in blocks if b.kind != "heading"]
            try:
                both = split.pieces("t", body) + split.pieces("t", [b._replace(kind="rule") for b in body])
            except split.SplitError as e:
                self.fail(None, where, f"cannot be cut into pieces: {e}", None)
                both = []
            self.cut[where] = both
        return self.cut[where]


def holds(pieces_, piece, comma_cut):
    """Whether the target's pieces hold the piece: the same hash, or a comma-cut clause whole."""
    if any(t.hash == piece.hash for t in pieces_):
        return True
    if comma_cut:
        text = " ".join(piece.text.split())
        for t in pieces_:
            whole = " ".join(t.text.split())
            for m in re.finditer(re.escape(text.rstrip(",")), whole):
                before, after = whole[:m.start()], whole[m.end():]
                if (not before or before.endswith(", ")) and (not after or after[0] in ",.;"):
                    return True
    return False


class Check:
    def __init__(self, root, tree):
        self.root, self.tree, self.targets = root, tree, Targets(tree, self.fail)
        self.failures = []

    def fail(self, src, key, what, line=None):
        where = f" ({src}.line.{line})" if src and line else ""
        self.failures.append(f"{key}{where}: {what}")

    def sources(self):
        """Step 1: the settings file, each clone and each pin. None when one is missing."""
        path = os.path.join(self.root, split.SETTINGS)
        try:
            with open(path, encoding="utf-8") as f:
                clones = json.load(f)["sources"]
        except (OSError, ValueError, KeyError):
            print(f"no settings file at {split.SETTINGS}, or it names no sources", file=sys.stderr)
            return None
        for name, src in split.SOURCES.items():
            clone = clones.get(name)
            if not clone or not os.path.isdir(clone):
                print(f"source {name}: no clone at the path {split.SETTINGS} names", file=sys.stderr)
                return None
            r = subprocess.run(["git", "-C", clone, "cat-file", "-e", f"{src['pin']}^{{commit}}"],
                               capture_output=True, timeout=60, env=split.clean_env())
            if r.returncode:
                print(f"source {name}: pin {src['pin']} is not a commit in its clone", file=sys.stderr)
                return None
        return clones

    def run(self):
        clones = self.sources()
        if clones is None:
            return 2
        base = self.tree.base()
        loaded = {}
        for name, src in split.SOURCES.items():
            path = f"{split.LEDGER_DIR}/{name}.jsonl".replace(os.sep, "/")
            text, old = self.tree.read(path), base.read(path) if base else None
            if text is None:
                if old is not None:
                    self.fail(src["key"], path, "a ledger in HEAD is gone from the tree")
                continue
            head, entries = split.read_ledger(text)
            for e in entries:
                missing = [f for f in split.FIELDS if f not in e]
                if missing:
                    self.fail(src["key"], e.get("id", path), f"an entry without {', '.join(missing)}")
                    for f in missing:
                        e[f] = [] if f == "kinds" else None
            text = "\n".join([json.dumps(head)] + [json.dumps(e) for e in entries])
            blocks = split.parse(split.read_source(clones[name], src["pin"], src["file"]))
            pcs = split.pieces(src["key"], blocks, head.get("cuts", {}))
            loaded[name] = (head, entries, pcs, blocks, old, text)
        if not loaded:
            for f in self.failures:
                print(f)
            if not self.failures:
                print("no ledger yet: nothing to check")
            return 1 if self.failures else 0
        for name, (head, entries, pcs, blocks, old, text) in loaded.items():
            key = split.SOURCES[name]["key"]
            lines = {p.key: p.line for p in pcs}
            for d in split.compare(split.header(name, head.get("cuts", {})), pcs, text):
                if d.startswith("ledger "):
                    self.fail(key, f"{split.LEDGER_DIR}/{name}.jsonl", d)
                else:
                    piece, what = d.split(": ", 1)
                    self.fail(key, piece, what, lines.get(piece))
            if old is not None:
                before = {e["id"]: e for e in split.read_ledger(old)[1]}
                for e in entries:
                    was = before.get(e["id"])
                    if was and was["outcome"] != "pending" and e["outcome"] == "pending":
                        self.fail(key, e["id"], f"set back to pending from {was['outcome']}", lines.get(e["id"]))
        self.outcomes(loaded)
        for f in self.failures:
            print(f)
        return 1 if self.failures else 0

    # ---- Step 5: each outcome holds ---------------------------------------------

    def outcomes(self, loaded):
        index, self.by_key = {}, {}
        for name, (head, entries, pcs, blocks, _, _) in loaded.items():
            src = split.SOURCES[name]["key"]
            by_key = {p.key: p for p in pcs}
            self.by_key.update(by_key)
            by_block = {b.key: b for b in blocks}
            owner = {p.key: by_block[re.sub(r"\.s\d+(\.c\d+)?$", "", p.key)[len(src) + 1:]] for p in pcs}
            for e in entries:
                if e["id"] in by_key:
                    index[e["id"]] = (name, e, by_key[e["id"]], owner[e["id"]], head.get("cuts", {}))
        for key, (name, e, piece, block, cuts) in index.items():
            src = split.SOURCES[name]["key"]
            outcome, line = e.get("outcome"), piece.line
            if outcome not in OUTCOMES:
                self.fail(src, key, f"unknown outcome {outcome!r}", line)
            elif outcome == "changed upstream":
                self.fail(src, key, "changed upstream needs a ledger that spans two pins (not in #2)", line)
            elif outcome == "dropped":
                if not e.get("answer"):
                    self.fail(src, key, "dropped with no answer naming the owner's yes", line)
            elif outcome == "kept":
                self.kept(src, key, piece, block, e, cuts)
            elif outcome in ("reworded", "converted"):
                self.exists(src, key, e.get("target"), line)
                if not e.get("why"):
                    self.fail(src, key, f"{outcome} with no why", line)
            elif outcome == "made general":
                self.exists(src, key, e.get("target"), line)
                if not e.get("why"):
                    self.fail(src, key, "made general with no why", line)
                if not e.get("detail"):
                    self.fail(src, key, "made general with no detail", line)
                else:
                    self.detail(src, key, e["detail"], line)
            elif outcome == "held for a project":
                self.draft(src, key, e.get("target"), line)
            elif outcome == "merged":
                self.merged(src, key, piece, block, e.get("target"), index)

    def resolve(self, target):
        """The blocks a rule or section target names, or a reason it names nothing."""
        if not target:
            return None, "no target"
        if "#" in target:
            path, heading = target.split("#", 1)
            sections = self.targets.sections(path)
            if sections is None:
                return None, f"target file {path} is not in git's index"
            if heading not in sections:
                return None, f"target section {target} does not exist"
            if len(sections[heading]) > 1:
                places = ", ".join(f"{path}:{b.line}" for b, _ in sections[heading])
                return None, f"target section {target} is found in {places}"
            return (target, *sections[heading][0]), None
        if not target.startswith("rule."):
            return None, f"target {target} is neither a core rule's key nor a section's path"
        found = self.targets.rule(target)
        if len(found) != 1 or found[0][2] is None:
            places = ", ".join(f"{p}:{n}" for p, n, _ in found) or "no tracked Markdown file"
            return None, f"core rule {target} is found in {places}"
        path, _, block = found[0]
        return (f"{path}#{target}", None, [block]), None

    def exists(self, src, key, target, line):
        if self.resolve(target)[1]:
            self.fail(src, key, self.resolve(target)[1], line)

    def kept(self, src, key, piece, block, e, cuts):
        got, why = self.resolve(e.get("target"))
        if why:
            self.fail(src, key, why, piece.line)
        elif block.kind == "heading":
            heading = got[1]
            if heading is None or heading.text != piece.text:
                self.fail(src, key, "kept heading is not the heading of its target section", piece.line)
        else:
            m = re.search(r"\.c(\d+)$", key)
            before = self.by_key.get(f"{key[:m.start()]}.c{int(m.group(1)) - 1}") if m else None
            comma = bool(m) and (piece.text.endswith(",") or bool(before and before.text.endswith(",")))
            if not holds(self.targets.pieces(got[0], got[2]), piece, comma):
                self.fail(src, key, f"kept, but {e['target']} does not hold its text", piece.line)

    def detail(self, src, key, detail, line):
        if detail.startswith(("setting.", "adapter.")):
            sections = self.targets.sections(SETTINGS_LIST[0])
            listed = (sections or {}).get(SETTINGS_LIST[1]) or []
            if not any(b.kind == "rule" and b.key == detail for _, under in listed for b in under):
                self.fail(src, key, f"detail {detail} is not in \"{SETTINGS_LIST[1]}\" of the root {SETTINGS_LIST[0]}", line)
        else:
            self.draft(src, key, detail, line)

    def draft(self, src, key, target, line):
        path, _, rule = (target or "").partition("#")
        if not rule.startswith("localrule.") or path not in self.tree.files() or not any(
                b for _, _, b in self.targets.rule(rule, [path])):
            self.fail(src, key, f"draft rule {target} does not exist", line)

    def merged(self, src, key, piece, block, target, index):
        if target not in index:
            self.fail(src, key, f"merged into {target}, which is no piece of either ledger", piece.line)
            return
        _, other, opiece, oblock, _ = index[target]
        same_source = target.split(".")[0] == key.split(".")[0]
        if other.get("outcome") not in FINAL:
            self.fail(src, key, f"merged into {target}, whose outcome is {other.get('outcome')}", piece.line)
        if same_source:
            ok = target != key and opiece.hash == piece.hash
        elif block.kind in ("heading", "loop", "paragraph", "italic"):
            ok = opiece.hash == piece.hash and oblock.step == block.step
        else:
            ok = bool(rule_numbers(block) & rule_numbers(oblock))
        if not ok:
            self.fail(src, key, f"merged into {target}, which is not the same text or the same rule", piece.line)


def rule_numbers(block):
    """The rule numbers a rule's key or a background bullet's bold title names."""
    if block.kind == "rule":
        return {tuple(block.key.split(".")[1:3])}
    if block.kind == "background" and block.text.startswith("**"):
        title = block.text[2:].split("**")[0]
        lead = re.match(r"^((?:(?:\d+|A)\.\d+(?:, )?)+)", title)
        if lead:
            return {(a.lower(), b) for a, b in NUMBERS.findall(lead.group(1))}
    return set()


def main(argv, root=split.ROOT):
    if argv == ["--staged"]:
        tree = Tree(root, "staged")
    elif len(argv) == 2 and argv[0] == "--commit":
        tree = Tree(root, "commit", argv[1])
        if not tree.git("rev-parse", "--verify", "-q", argv[1] + "^{commit}"):
            print(f"check.py: {argv[1]} is not a commit", file=sys.stderr)
            return 1
    elif not argv:
        tree = Tree(root)
    else:
        print("usage: check.py [--staged | --commit <sha>]", file=sys.stderr)
        return 1
    try:
        return Check(root, tree).run()
    except split.SplitError as e:
        print(f"check.py: {e}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
