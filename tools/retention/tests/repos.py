"""Throwaway git repositories for the check's tests: two made-up sources and a repository under check."""

import contextlib
import io
import json
import os
import subprocess
import tempfile
from unittest import mock

import check
import split

SOURCE_ONE = """# Steps one

## 1. Start

- **1.1** The lid is opened on a dry bench.
- **1.2** The gauge is read twice; the card is filled in, signed, and filed.

### Where these come from

*Backs 1.1.*

- **1.1 The bench.** A drop reached the gauge once. Its reading drifted.
- **1.1, 1.2 Both.** One afternoon gave both.

## 2. Measure

- **2.1** The reading is written down.

### Where these come from

*Backs 1.1.*

- **2.1 Asked.** The helper said "keep the bench dry" twice.
"""

SOURCE_TWO = """# Steps two

## 1. Start

- **1.1** The lid is opened on a dry bench.
- **1.2** The card is kept.

### Where these come from

- **1.1 Why.** The bench was wet once.
"""

GIT = ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "core.hooksPath=/dev/null"]


def git(where, *args, env=None):
    r = subprocess.run(["git", "-C", where, *GIT, *args], capture_output=True, text=True, timeout=60,
                       env=env or split.clean_env())
    if r.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr}")
    return r.stdout


class Repos:
    """Two source clones at a pin each, and a repository holding ledgers and targets."""

    def __init__(self, one=SOURCE_ONE, two=SOURCE_TWO):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.join(self.tmp.name, "repo")
        sources, clones = {}, {}
        for name, key, text in (("one", "aa", one), ("two", "bb", two)):
            clone = os.path.join(self.tmp.name, name)
            os.makedirs(clone)
            with open(os.path.join(clone, "WORKFLOW.md"), "w", encoding="utf-8") as f:
                f.write(text)
            git(clone, "init", "-q")
            git(clone, "add", "WORKFLOW.md")
            git(clone, "commit", "-q", "-m", "source")
            sources[name] = {"key": key, "file": "WORKFLOW.md", "pin": git(clone, "rev-parse", "HEAD").strip()}
            clones[name] = clone
        self.patch = mock.patch.dict(split.SOURCES, sources, clear=True)
        self.patch.start()
        os.makedirs(os.path.join(self.root, ".reverse-ponytail"))
        git(self.root, "init", "-q")
        self.write(split.SETTINGS, json.dumps({"sources": clones}))
        self.write(".gitignore", ".reverse-ponytail/sources.local.json\nignored/\n")
        self.stage(".gitignore")

    def close(self):
        self.patch.stop()
        self.tmp.cleanup()

    def write(self, path, text):
        full = os.path.join(self.root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(text)

    def stage(self, *paths):
        git(self.root, "add", *paths)

    def commit(self):
        git(self.root, "commit", "-q", "-m", "change")

    def ledger_path(self, name):
        return f"{split.LEDGER_DIR}/{name}.jsonl"

    def new_ledgers(self):
        """Both ledgers as the splitter writes them: every piece pending."""
        for name in split.SOURCES:
            pcs = split.load(name, self.root)[0]
            self.write(self.ledger_path(name), split.write_ledger(split.header(name), pcs))

    def rows(self, name):
        with open(os.path.join(self.root, self.ledger_path(name)), encoding="utf-8") as f:
            return [json.loads(line) for line in f.read().splitlines()]

    def save(self, name, rows):
        self.write(self.ledger_path(name), "\n".join(json.dumps(r, separators=(",", ":")) for r in rows) + "\n")

    def set(self, key, **fields):
        """Give one entry new values; its source is named by the key's first part."""
        name = next(n for n, s in split.SOURCES.items() if key.startswith(s["key"] + "."))
        rows = self.rows(name)
        entry = next(r for r in rows[1:] if r["id"] == key)
        entry.update(fields)
        self.save(name, rows)

    def map(self):
        """docs/sources.md written from the ledgers and the core as split.py mapping writes it, staged."""
        split.mapping(self.root)
        self.stage(split.MAPPING)

    def check(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = check.main(list(argv), root=self.root)
        return code, out.getvalue() + err.getvalue()
