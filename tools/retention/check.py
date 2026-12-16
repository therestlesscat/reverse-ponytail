"""The retention check (#2's plan, "The check"): every piece of both sources is accounted for.

    python3 tools/retention/check.py             the working tree, before a commit ask
    python3 tools/retention/check.py --staged    what is staged (the pre-commit hook)
    python3 tools/retention/check.py --commit X  commit X and its message
        [--since R]                              and every commit from R to X: the pre-push hook,
                                                 R all zeros for a new branch (what no remote has)
    python3 tools/retention/check.py --message F the leak check of a commit message (commit-msg)
    python3 tools/retention/check.py --release   also the release gate
    python3 tools/retention/check.py --read K... record that pieces were read against their targets

Exit 1 on any failure, 2 when a source or its pin is missing, 0 otherwise. A
failure is one line: the piece's key, its source line's key and what failed,
never the piece's text.
"""

import hashlib
import json
import os
import re
import subprocess
import sys

import split

# The reader, shared with the key check (#24); no bytecode cache in the plugin's folder.
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "plugin", "lib"))
from reader import Tree  # noqa: E402

OUTCOMES = ("pending", "kept", "reworded", "made general", "converted", "merged",
            "held for a project", "changed upstream", "dropped")
FINAL = ("kept", "reworded", "made general", "converted")
SETTINGS_LIST = ("WORKFLOW.md", "Settings and adapters")
# Each source's draft local workflow, and the section of it that names its settings (#3, 3n).
DRAFTS = "drafts/{}/WORKFLOW.md"
DRAFT_SETTINGS = "Settings"
NUMBERS = re.compile(r"\b(\d+|A)\.(\d+)\b")
WORD = re.compile(r"\w+")
ZERO = "0" * 40


def words(text):
    """A text's words, case folded, so punctuation and whitespace count for nothing."""
    return WORD.findall(text.casefold())


def quote_texts(text):
    """The text inside each quote of a piece, in order, as the splitter counts them."""
    return [text[m.start() + 1:m.end() - 1] for m in split.QUOTE.finditer(split._plain(text))]


def _level(line):
    return len(line) - len(line.lstrip("#"))


class Targets:
    """The Markdown files of the tree, read as targets, and where each key and heading is."""

    def __init__(self, tree, fail):
        self.tree, self.fail, self.cache, self.cut = tree, fail, {}, {}

    def blocks(self, path):
        """(blocks, lines) of a file, or None; a file the parser stops on is a failure and holds nothing."""
        if path not in self.cache:
            text = self.tree.read(split.on_disk(path))
            got = None
            if text is not None:
                try:
                    got = (split.parse(text, target=True), text.split("\n"))
                except split.SplitError as e:
                    self.fail(None, path, f"cannot be read as a target: {e}", None)
            self.cache[path] = got
        return self.cache[path]

    def markdown(self):
        # Of plugin/, the core's folder alone holds targets: a rule only in an adapter, a template or a
        # skill is found nowhere (#24). The root still holds a copy of the core's files, which are no targets
        # of their own; they go in #64's next commit, and this line with them.
        copies = (split.CORE, split.BACKGROUNDS, "CHANGES.md")
        return sorted(p for p in self.tree.files()
                      if p.endswith(".md") and not p.startswith("tools/retention/") and p not in copies
                      and (p.startswith(split.CORE_FOLDER) or not p.startswith("plugin/")))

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
        """{heading path: [(heading block, blocks under it)]} of one file. The title, a level-1
        heading, has the empty path, so `WORKFLOW.md#` names it; the blocks under it are those before
        the next heading of any level, the file's opening."""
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
            under = []
            for c in blocks[i + 1:]:
                if c.kind == "heading" and (level == 1 or _level(lines[c.line - 1]) <= level):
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
                both = (split.pieces("t", body), split.pieces("t", [b._replace(kind="rule") for b in body]))
            except split.SplitError as e:
                self.fail(None, where, f"cannot be cut into pieces: {e}", None)
                both = ([], [])
            self.cut[where] = both
        return self.cut[where]


def holds(cuts, piece, comma_cut):
    """Whether the target's pieces, cut either way, hold the piece: the same hash, or a comma-cut clause whole."""
    pieces_ = [t for cut in cuts for t in cut]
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
        self.failures, self.listed, self.kept_at, self.index, self.comma = [], [], {}, {}, {}
        self.patterns, self.reading_list, self.seen, self.old_pieces = {}, [], set(), {}

    def old_piece(self, key):
        """The piece a line changed upstream was cut from, where it was read back (split.old_pieces)."""
        p = self.old_pieces.get(key)
        return None if isinstance(p, str) else p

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

    def load(self):
        """Steps 1 and 2: the sources and the ledgers. None, or an exit code to stop with."""
        clones = self.sources()
        if clones is None:
            return None, 2
        self.clones = clones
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
            self.old_pieces.update(split.old_pieces(src["key"], clones[name], entries))
        return loaded, None

    def steps(self, loaded):
        """Steps 3 to 8 on the loaded ledgers."""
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
                self.against_head(name, key, head, entries, blocks, old, lines)
        self.outcomes(loaded)
        self.draft_settings()
        self.mapping(loaded)
        self.counts()
        self.readings()
        self.owner_quotes(loaded)
        self.scan_tree(self.tree)

    def run(self, release=False, since=None):
        loaded, code = self.load()
        if code is not None:
            return code
        if not loaded:
            if release:
                self.fail(None, "--release", "no ledger, so no piece is accounted for")
            for f in self.failures:
                print(f)
            if not self.failures:
                print("no ledger yet: nothing to check")
            return 1 if self.failures else 0
        self.steps(loaded)
        if self.tree.mode == "commit":
            self.scan(self.tree.message(self.tree.sha), f"the message of {self.tree.sha[:12]}")
            if since:
                self.pushed(since)
        if release:
            for name in split.SOURCES:
                if name not in loaded:
                    self.fail(None, f"{split.LEDGER_DIR}/{name}.jsonl", "no ledger at the release")
            self.release()
        for f in self.failures:
            print(f)
        for note in self.listed:
            print(f"listed: {note}")
        for note in self.reading_list:
            print(f"reading list: {note}")
        return 1 if self.failures else 0

    def message(self, path):
        """--message: the leak check of a commit message, with the ledgers as staged."""
        loaded, code = self.load()
        if code is not None:
            return code
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
        # What git commits: with `commit -v` the file also holds the diff below a scissors line,
        # and git strips that and its comment lines only after this hook.
        mark = (self.tree.git("config", "core.commentChar") or "#").strip()
        mark = mark if len(mark) == 1 else "#"
        lines = text.splitlines()
        cut = next((i for i, line in enumerate(lines) if line == f"{mark} ------------------------ >8 ------------------------"), len(lines))
        text = "\n".join("" if line.startswith(mark) else line for line in lines[:cut])
        self.owner_quotes(loaded, outcomes=False)
        self.scan(text, "the commit message")
        for f in self.failures:
            print(f)
        return 1 if self.failures else 0

    def read(self, keys):
        """--read: write each named piece's reading hash into its ledger line, from the targets as staged."""
        loaded, code = self.load()
        if code is not None:
            return code
        self.steps(loaded)
        if any("an entry without" in f for f in self.failures):
            for f in self.failures:
                print(f)
            print("check.py --read: a ledger has entries without fields; mend them first", file=sys.stderr)
            return 1
        bad = [k for k in keys if k not in self.reading]
        bad += [k for k in keys if any(f.startswith(k + " ") or f.startswith(k + ":") for f in self.failures)]
        if bad:
            for f in self.failures:
                print(f)
            print(f"check.py --read: not read, as unknown or failing: {', '.join(sorted(set(bad)))}", file=sys.stderr)
            return 1
        for name, (head, entries, *_rest) in loaded.items():
            path = os.path.join(self.root, split.LEDGER_DIR, f"{name}.jsonl")
            with open(path, encoding="utf-8") as f:
                on_disk = f.read()
            if on_disk != self.tree.read(f"{split.LEDGER_DIR}/{name}.jsonl"):
                print(f"check.py --read: {split.LEDGER_DIR}/{name}.jsonl has unstaged changes; stage them first", file=sys.stderr)
                return 1
            changed = False
            for e in entries:
                if e["id"] in keys:
                    e["read"], changed = self.reading[e["id"]], True
            if changed:
                with open(path, "w", encoding="utf-8") as f:
                    f.write("\n".join([json.dumps(head, separators=(",", ":"))] +
                                      [json.dumps(e, separators=(",", ":")) for e in entries]) + "\n")
        for k in keys:
            print(f"{k}: read {self.reading[k]}")
        return 0

    def against_head(self, name, key, head, entries, blocks, old, lines):
        """Each line of HEAD's ledger against its line now: a decision not set back to pending, an owner
        mark not taken off without an answer. At a new pin (#33) a line's key moves, so HEAD's lines are
        paired by the carry's own key map; a line changed upstream stays, and as it was."""
        bhead, bentries = split.read_ledger(old)
        moved = (bhead.get("pin"), bhead.get("file")) != (head.get("pin"), head.get("file"))
        keymap = self.pin_keymap(name, bhead, bentries, head, blocks, entries) if moved else {}
        staged = {e["id"]: e for e in entries}
        for was in bentries:
            bid = was["id"]
            if was.get("outcome") == split.UPSTREAM:
                e = staged.get(bid)
                fresh = e is not None and bool(e.get("answer")) and e.get("answer") != was.get("answer")
                back = staged.get(bid.rsplit("@", 1)[0])
                if e is None and back is not None and back["hash"] == was["hash"] and back["outcome"] == (was.get("was") or {}).get("outcome") \
                        and all(back.get(f) == was.get(f) for f in ("target", "detail", "kinds")):
                    continue  # its piece is back at its own key, as a comma cut put back makes it, with the decision it held
                if e is None:
                    self.fail(key, bid, "changed upstream in HEAD and gone: its decision, and the owner quotes "
                                        "the leak check looks for by it, would leave with it")
                elif any(e.get(f) != was.get(f) for f in ("hash", "was", "outcome", "target", "detail", "kinds")) and not fresh:
                    self.fail(key, bid, "changed upstream in HEAD and edited, with no answer naming the owner's yes")
                continue
            nid = keymap.get(bid, bid)
            if nid not in staged and bid in staged and staged[bid]["hash"] == was["hash"]:
                nid = bid  # brought back to its own key, as a comma cut put back makes the same piece again
            e = staged.get(nid)
            if e is None:
                if moved and was.get("outcome") != "pending":
                    self.fail(key, bid, f"{was['outcome']} at {bhead.get('pin')}, and no line at "
                                        f"{head.get('pin')} carries its decision")
                continue
            if nid == bid and e["hash"] != was["hash"]:
                continue  # new text at the key: HEAD's line was carried elsewhere, or let go as pending
            if was["outcome"] != "pending" and e["outcome"] == "pending":
                self.fail(key, nid, f"set back to pending from {was['outcome']}", lines.get(nid))
            self.kinds(key, e, was, lines.get(nid))

    def pin_keymap(self, name, bhead, bentries, head, blocks, entries):
        """HEAD's keys to their keys at the new pin: the carry's own map. Where the carry stops for lines
        settled by hand, a line is paired with the one line of its text and step now, or its `@pin` line."""
        src = split.SOURCES[name]["key"]
        try:
            old_blocks = split.parse(split.read_source(self.clones[name], bhead["pin"], bhead["file"]))
            return split.carry(src, bhead, bentries, old_blocks, blocks, head)[2]
        except split.SplitError:
            pass
        ids = {e["id"] for e in entries}
        by = {}
        for e in entries:
            by.setdefault((e["hash"], split.step_of(e["id"])), []).append(e["id"])
        keymap = {}
        for e in bentries:
            if e.get("outcome") == split.UPSTREAM:
                continue
            fits = by.get((e["hash"], split.step_of(e["id"])), [])
            if f"{e['id']}@{bhead.get('pin')}" in ids:
                keymap[e["id"]] = f"{e['id']}@{bhead.get('pin')}"
            elif len(fits) == 1:
                keymap[e["id"]] = fits[0]
        return keymap

    # ---- Step 6: quote kinds against HEAD ----------------------------------------

    def kinds(self, src, e, was, line):
        """A quote taken off `owner` needs an answer naming the owner's yes to it: a new one, not
        an answer the entry already had in HEAD for another reason."""
        old, new = was.get("kinds") or [], e.get("kinds") or []
        fresh = bool(e.get("answer")) and e.get("answer") != was.get("answer")
        for n, (a, b) in enumerate(zip(old, new), 1):
            if a == b:
                continue
            if a == "owner" and not fresh:
                self.fail(src, e["id"], f"quote {n} changed from owner to {b} with no answer naming the owner's yes", line)
            else:
                self.listed.append(f"{e['id']} ({src}.line.{line}): quote {n} changed from {a} to {b}")

    # ---- Step 7: kept text counted --------------------------------------------------

    def counts(self):
        for (where, hash_), keys in self.kept_at.items():
            if all(self.index[k][3].kind == "heading" for k in keys):
                have = 1
            else:
                have = max(sum(1 for t in cut if t.hash == hash_) for cut in self.targets.cut.get(where, ([],)))
            if len(keys) > have:
                for key in keys:
                    src, line = key.split(".")[0], self.by_key[key].line
                    self.fail(src, key, f"one of {len(keys)} kept pieces of one text, which {where} holds {have} times", line)

    # ---- Step 8: readings -----------------------------------------------------------

    def readings(self):
        """Each piece's reading hash: SHA-256, first 16 hex digits, of the JSON array [target text,
        outcome, target, detail, kinds, why, answer] written with no spaces, as UTF-8 with non-ASCII
        characters not escaped; a block's text is as the parser gives it (a rule without its anchor)."""
        self.reading, self.unread = {}, set()
        for key, (name, e, piece, block, _) in self.index.items():
            text = self.target_text(e, piece)
            fields = [text, e.get("outcome"), e.get("target"), e.get("detail"), e.get("kinds"), e.get("why"), e.get("answer")]
            self.reading[key] = hashlib.sha256(
                json.dumps(fields, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()[:16]
            if e.get("read") != self.reading[key]:
                self.unread.add(key)
        # A line changed upstream is read against the source's new wording (#33): its reading takes its
        # own fields, the text it came from being the source's at its old pin, its target's text as it
        # stands, and the pin it was read at, so a later change to either asks it to be read again.
        for key, (name, e) in getattr(self, "upstream", {}).items():
            target = e.get("target") or ""
            now = self.index[target][2].text if target in self.index else self.block_text(target) if target else ""
            fields = [e.get("hash"), e.get("was"), e.get("outcome"), e.get("target"), e.get("detail"),
                      e.get("kinds"), e.get("why"), e.get("answer"), now, split.SOURCES[name]["pin"]]
            self.reading[key] = hashlib.sha256(
                json.dumps(fields, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()[:16]
            if e.get("read") != self.reading[key]:
                self.unread.add(key)

    def block_text(self, target, piece=None):
        """A rule's block, a section's blocks (for a kept piece only the block holding it,
        issue2.question.13; a kept heading, its section's heading), or ""."""
        got, why = self.resolve(target)
        if why:
            return ""
        blocks = got[2]
        if piece is not None:
            if self.index[piece.key][3].kind == "heading":
                return got[1].text if got[1] else ""
            for b in blocks:
                try:
                    cut = (split.pieces("t", [b]), split.pieces("t", [b._replace(kind="rule")]))
                except split.SplitError:
                    break
                if holds(cut, piece, self.comma.get(piece.key, False)):
                    return b.text
        return "\n".join(b.text for b in blocks)

    def local_text(self, target):
        path, _, rule = (target or "").partition("#")
        if path in self.tree.files():
            found = [b for _, _, b in self.targets.rule(rule, [path]) if b]
            if found:
                return found[0].text
        return ""

    def target_text(self, e, piece):
        outcome, target = e.get("outcome"), e.get("target")
        if outcome == "kept":
            return self.block_text(target, piece)
        if outcome in ("reworded", "converted"):
            return self.block_text(target)
        if outcome == "made general":
            detail = e.get("detail") or ""
            if detail.startswith(("setting.", "adapter.")):
                listed = (self.targets.sections(SETTINGS_LIST[0]) or {}).get(SETTINGS_LIST[1]) or []
                found = [b.text for _, under in listed for b in under if b.kind == "rule" and b.key == detail]
                detail_text = found[0] if found else ""
            else:
                detail_text = self.local_text(detail)
            return self.block_text(target) + "\n" + detail_text
        if outcome == "held for a project":
            return self.local_text(target)
        if outcome == "merged" and target in self.index:
            _, other, opiece, _, _ = self.index[target]
            return f"{opiece.hash} {other.get('outcome')} {other.get('target')}"
        return ""

    # ---- Step 9: no owner's quote leaks ----------------------------------------------

    def owner_quotes(self, loaded, outcomes=True):
        """The word runs each quote marked `owner` is looked for by (issue2.question.4), and the
        reading list; a piece holding one cannot be kept, reworded or made general."""
        shared, owners = set(), []
        for name, (head, entries, pcs, blocks, _, _) in loaded.items():
            src = split.SOURCES[name]["key"]
            by_key = {p.key: p for p in pcs}
            for e in entries:
                # a line changed upstream is scanned for by its text at its old pin (#33)
                p = by_key.get(e["id"]) or self.old_piece(e["id"])
                if p is None:
                    continue
                kinds = e.get("kinds") or []
                for n, text in enumerate(quote_texts(p.text), 1):
                    kind, w = (kinds[n - 1] if n <= len(kinds) else None), tuple(words(text))
                    if kind in ("term", "label"):
                        shared.add(w)
                    elif kind == "owner":
                        owners.append((src, e, p if e["id"] in by_key else p._replace(line=None), n, w))
        for src, e, p, n, w in owners:
            if outcomes and e.get("outcome") in ("kept", "reworded", "made general"):
                self.fail(src, e["id"], f"holds owner quote {n}, so it cannot be {e['outcome']}: "
                                        "convert, merge, hold or drop it", p.line)
            if len(w) <= 2 or w in shared:
                self.reading_list.append(f"{e['id']} quote {n}")
                continue
            for run in ([w] if len(w) <= 5 else [w[i:i + 6] for i in range(len(w) - 5)]):
                self.patterns.setdefault(run, []).append((src, e["id"], n, p.line))

    def scan(self, text, where):
        """Fail each owner quote whose words, or a six-word run of them, are in the text."""
        if not self.patterns or not text:
            return
        located = [(w, n) for n, line in enumerate(text.splitlines(), 1) for w in words(line)]
        seq = [w for w, _ in located]
        for length in sorted({len(r) for r in self.patterns}):
            for i in range(len(seq) - length + 1):
                for src, key, n, line in self.patterns.get(tuple(seq[i:i + length]), ()):
                    if (key, n, where) not in self.seen:
                        self.seen.add((key, n, where))
                        self.fail(src, key, f"owner quote {n} found in {where}:{located[i][1]}", line)

    def scan_tree(self, tree, label=None):
        if not self.patterns:
            return
        for path, text in tree.texts().items():
            self.scan(text, f"{path} in {label}" if label else path)

    def pushed(self, since):
        """Every commit of a push before its tip: its files and its message."""
        args = (["rev-list", self.tree.sha, "--not", "--remotes"] if since == ZERO
                else ["rev-list", f"{since}..{self.tree.sha}"])
        out = self.tree.git(*args)
        if out is None:
            self.fail(None, "--since", f"cannot list the commits from {since} to {self.tree.sha}")
            return
        for sha in out.split():
            if sha != self.tree.sha:
                self.scan_tree(Tree(self.root, "commit", sha), sha[:12])
                self.scan(self.tree.message(sha), f"the message of {sha[:12]}")

    # ---- Step 10: the release gate ------------------------------------------------------

    def release(self):
        if self.tree.read(split.MAPPING) is None:
            self.fail(None, split.MAPPING, "missing at the release")
        for key, (name, e, piece, block, _) in self.index.items():
            src, line = split.SOURCES[name]["key"], piece.line
            if e.get("outcome") == "pending":
                self.fail(src, key, "pending at the release", line)
            if "unmarked" in (e.get("kinds") or []):
                self.fail(src, key, "a quote unmarked at the release", line)
            if (e.get("outcome") != "kept" or piece.flags) and key in self.unread:
                self.fail(src, key, "not read against its target as it stands (check.py --read)", line)
        for key, (name, e) in getattr(self, "upstream", {}).items():
            if "unmarked" in (e.get("kinds") or []):
                self.fail(split.SOURCES[name]["key"], key, "a quote unmarked at the release")
            if key in self.unread:
                self.fail(split.SOURCES[name]["key"], key, "changed upstream and not read against the source's "
                                                          "new wording (check.py --read)")

    # ---- Step 5: each outcome holds ---------------------------------------------

    def outcomes(self, loaded):
        index, self.by_key = self.index, {}
        self.upstream = {}
        for name, (head, entries, pcs, blocks, _, _) in loaded.items():
            src = split.SOURCES[name]["key"]
            by_key = {p.key: p for p in pcs}
            for e in entries:
                if e["id"] not in by_key and e.get("outcome") == split.UPSTREAM:
                    self.upstream[e["id"]] = (name, e)
                    self.changed_upstream(src, head, e)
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
            elif outcome == split.UPSTREAM:
                self.fail(src, key, "changed upstream, but its source still holds this piece", line)
            elif outcome == "dropped":
                if not e.get("answer"):
                    self.fail(src, key, "dropped with no answer naming the owner's yes", line)
                if not e.get("why"):
                    self.fail(src, key, "dropped with no why", line)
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
                self.held(src, key, piece)
            elif outcome == "merged":
                self.merged(src, key, piece, block, e, index)

    def resolve(self, target):
        """The blocks a rule or section target names, or a reason it names nothing."""
        if not target:
            return None, "no target"
        if "#" in target:
            path, heading = target.split("#", 1)
            sections = self.targets.sections(path)
            if sections is None:
                return None, f"target file {split.on_disk(path)} is not in git's index"
            if heading not in sections:
                return None, f"target section {target} does not exist"
            if len(sections[heading]) > 1:
                places = ", ".join(f"{split.on_disk(path)}:{b.line}" for b, _ in sections[heading])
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
                self.kept_at.setdefault((got[0], piece.hash), []).append(key)
        else:
            m = re.search(r"\.c(\d+)$", key)
            before = self.by_key.get(f"{key[:m.start()]}.c{int(m.group(1)) - 1}") if m else None
            comma = bool(m) and (piece.text.endswith(",") or bool(before and before.text.endswith(",")))
            self.comma[key] = comma
            cuts = self.targets.pieces(got[0], got[2])
            if not holds(cuts, piece, comma):
                self.fail(src, key, f"kept, but {e['target']} does not hold its text", piece.line)
            elif not comma:
                self.kept_at.setdefault((got[0], piece.hash), []).append(key)

    def detail(self, src, key, detail, line):
        if detail.startswith(("setting.", "adapter.")):
            sections = self.targets.sections(SETTINGS_LIST[0])
            listed = (sections or {}).get(SETTINGS_LIST[1]) or []
            if not any(b.kind == "rule" and b.key == detail for _, under in listed for b in under):
                self.fail(src, key, f"detail {detail} is not in \"{SETTINGS_LIST[1]}\" of {split.on_disk(SETTINGS_LIST[0])}", line)
        else:
            self.draft(src, key, detail, line)

    def draft(self, src, key, target, line):
        path, _, rule = (target or "").partition("#")
        if not rule.startswith("localrule.") or path not in self.tree.files() or not any(
                b for _, _, b in self.targets.rule(rule, [path])):
            self.fail(src, key, f"draft rule {target} does not exist", line)
        elif path != own_draft(src):
            self.fail(src, key, f"draft rule {target} is not in {own_draft(src)}, its own source's draft", line)

    def held(self, src, key, piece):
        """A held piece's text is no longer in a rule of the core: it moved to its project's draft.
        A background may still tell it, as backgrounds keep a rule's older wording."""
        text = " ".join(piece.text.split())
        for b in (self.targets.blocks(SETTINGS_LIST[0]) or ([], []))[0]:
            if b.kind == "rule" and text in " ".join(b.text.split()):
                self.fail(src, key, f"held for a project, but core rule {b.key} still holds its text", piece.line)
                return

    def draft_settings(self):
        """Each source's draft names, in its "Settings", every setting and adapter the core defines,
        but one the core marks retired (#34)."""
        listed = (self.targets.sections(SETTINGS_LIST[0]) or {}).get(SETTINGS_LIST[1]) or []
        keys = [b.key for _, under in listed for b in under
                if b.kind == "rule" and b.key.startswith(("setting.", "adapter.")) and not b.text.startswith("Retired")]
        for name, source in split.SOURCES.items():
            path = DRAFTS.format(name)
            sections = self.targets.sections(path) if path in self.tree.files() else None
            if sections is None:  # no draft, or one the parser stopped on, which is already a failure
                continue
            found = sections.get(DRAFT_SETTINGS)
            if not found:
                self.fail(source["key"], path, f"has no \"{DRAFT_SETTINGS}\" section")
                continue
            text = " ".join(b.text for _, under in found for b in under)
            for k in keys:
                if f"#{k})" not in text:
                    self.fail(source["key"], path, f"its \"{DRAFT_SETTINGS}\" names no line for {k}")

    def mapping(self, loaded):
        """docs/sources.md is what split.py mapping writes from the ledgers, the core and its backgrounds
        file as this tree holds them. Not yet added, it is not checked, as a ledger is not; once in HEAD it stays."""
        path, base = split.MAPPING, self.tree.base()
        have = self.tree.read(path)
        if have is None:
            if base and base.read(path) is not None:
                self.fail(None, path, "in HEAD, gone from the tree")
            return
        want = split.render(split.rows({name: v[1] for name, v in loaded.items()},
                                       self.tree.read(split.on_disk(split.CORE)) or "",
                                       self.tree.read(split.on_disk(split.BACKGROUNDS)) or ""))
        if have != want:
            a, b = have.splitlines(), want.splitlines()
            line = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b))) + 1
            self.fail(None, path, f"differs from what split.py mapping writes, from its line {line}: "
                                  "write it again with split.py mapping")

    def changed_upstream(self, src, head, e):
        """An old line its source no longer holds (#33): its key marked with the pin it was cut at,
        an earlier one, and `was` naming that pin and the outcome it held, which is kept."""
        key, was = e["id"], e.get("was")
        if not isinstance(was, dict) or not was.get("pin") or not key.endswith("@" + str(was.get("pin"))):
            self.fail(src, key, "changed upstream with no `was` naming the pin its key is marked with")
            return
        if was["pin"] == head.get("pin"):
            self.fail(src, key, "changed upstream, but its pin is the ledger's own")
        old = self.old_pieces.get(key)
        if isinstance(old, str):
            self.fail(src, key, f"changed upstream, but {old}")
        elif old is None:
            # unread, its owner quotes would escape the leak check
            self.fail(src, key, f"changed upstream, but its source at {was['pin']} holds no piece {key.rsplit('@', 1)[0]} "
                                "of its hash in the files and cuts its `was` names")
        elif len(e.get("kinds") or []) != len(old.quotes):
            self.fail(src, key, f"{len(e.get('kinds') or [])} quote kinds for {len(old.quotes)} quotes")
        if was.get("outcome") not in FINAL + ("merged", "held for a project", "dropped"):
            self.fail(src, key, f"changed upstream from {was.get('outcome')!r}, which held no decision")
        elif was["outcome"] in FINAL:
            self.exists(src, key, e.get("target"), None)

    def merged(self, src, key, piece, block, e, index):
        target = e.get("target")
        if target in getattr(self, "upstream", {}):
            # merged into a line its source no longer holds: it stays the decision it was (#33)
            if (self.upstream[target][1].get("was") or {}).get("outcome") not in FINAL:
                self.fail(src, key, f"merged into {target}, changed upstream from no final outcome", piece.line)
            return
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
        elif not same_source and opiece.hash != piece.hash and not e.get("why"):
            self.fail(src, key, f"merged into {target} of the other source, whose text differs, with no why", piece.line)


def own_draft(src):
    """The draft local workflow of the source whose key is `src`."""
    return DRAFTS.format(next(n for n, s in split.SOURCES.items() if s["key"] == src))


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
    """check.py [--staged | --commit <sha> [--since <sha>]] [--release], --message <file>, or --read <key>..."""
    if argv[:1] == ["--read"]:
        if len(argv) < 2:
            print("usage: check.py --read <key>...", file=sys.stderr)
            return 1
        return _guard(lambda: Check(root, Tree(root, "staged")).read(argv[1:]))
    if len(argv) == 2 and argv[0] == "--message":
        return _guard(lambda: Check(root, Tree(root, "staged")).message(argv[1]))
    release = "--release" in argv
    argv = [a for a in argv if a != "--release"]
    since = None
    if len(argv) == 4 and argv[0] == "--commit" and argv[2] == "--since":
        since, argv = argv[3], argv[:2]
    if argv == ["--staged"]:
        tree = Tree(root, "staged")
    elif len(argv) == 2 and argv[0] == "--commit":
        sha = Tree(root).git("rev-parse", "--verify", "-q", argv[1] + "^{commit}")
        if not sha:
            print(f"check.py: {argv[1]} is not a commit", file=sys.stderr)
            return 1
        tree = Tree(root, "commit", sha.strip())
    elif not argv:
        tree = Tree(root)
    else:
        print("usage: check.py [--staged | --commit <sha> [--since <sha>]] [--release] | --message <file>"
              " | --read <key>...", file=sys.stderr)
        return 1
    return _guard(lambda: Check(root, tree).run(release, since))


def _guard(run):
    try:
        return run()
    except (split.SplitError, OSError) as e:
        print(f"check.py: {e}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
