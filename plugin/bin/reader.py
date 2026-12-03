"""The reader of a repository's files (#24): its files as the working tree, the index or a commit
holds them, and the tree it is compared with. Moved from tools/retention/check.py; the retention
check and the key check read through it."""

import os
import subprocess

BLOBS = {}


def cat_blobs(root, shas):
    """Blob texts by id, read in one git call."""
    r = subprocess.run(["git", "-C", root, "cat-file", "--batch"], input=("\n".join(shas) + "\n").encode(),
                       capture_output=True, timeout=60)
    if r.returncode:
        raise OSError(f"git cat-file: {r.stderr.decode('utf-8', 'replace').strip()}")
    data, i, out = r.stdout, 0, {}
    for sha in shas:
        nl = data.index(b"\n", i)
        size = int(data[i:nl].split()[2])
        out[sha] = data[nl + 1:nl + 1 + size].decode("utf-8", "replace")
        i = nl + 1 + size + 1
    return out


class Tree:
    """The files of this repository as one mode sees them, and the tree it is compared with."""

    def __init__(self, root, mode="work", sha=None):
        self.root, self.mode, self.sha = root, mode, sha
        self._files = None

    def git(self, *args):
        # This repository's own calls keep git's variables: a temporary index is read as given.
        r = subprocess.run(["git", "-C", self.root, *args], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=60)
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
                with open(os.path.join(self.root, path), encoding="utf-8", errors="replace") as f:
                    return f.read()
            except OSError:
                return None
        return self.git("show", f"{self.sha}:{path}" if self.mode == "commit" else f":{path}")

    def texts(self):
        """Every tracked file's text, for the leak check: from disk, or blobs read in one git call."""
        if self.mode == "work":
            return {p: self.read(p) for p in sorted(self.files())}
        if self.mode == "commit":
            records = [r.split("\t", 1) for r in (self.git("ls-tree", "-r", "-z", self.sha) or "").split("\0") if r]
            pairs = [(path, head.split()[2]) for head, path in records if head.split()[1] == "blob"]
        else:
            records = [r.split("\t", 1) for r in (self.git("ls-files", "-s", "-z") or "").split("\0") if r]
            pairs = [(path, head.split()[1]) for head, path in records if head.split()[0] != "160000"]
        need = sorted({sha for _, sha in pairs if sha not in BLOBS})
        if need:
            BLOBS.update(cat_blobs(self.root, need))
        return {path: BLOBS[sha] for path, sha in pairs}

    def message(self, sha):
        return self.git("log", "-1", "--format=%B", sha) or ""

    def base(self):
        """The tree this one is compared with: HEAD, or the commit's first parent."""
        ref = f"{self.sha}^" if self.mode == "commit" else "HEAD"
        sha = self.git("rev-parse", "--verify", "-q", ref + "^{commit}")
        return Tree(self.root, "commit", sha.strip()) if sha else None
