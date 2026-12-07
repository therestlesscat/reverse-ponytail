"""The plugin's copy of the core (#24, part 1): plugin/core/ holds the root's core files, byte for byte:
the rules, their backgrounds (#27) and the changelog.

    python3 tools/plugin/build.py               write plugin/core/ from the root files
    python3 tools/plugin/build.py --check       the working tree: is plugin/core/ what the script would write
    python3 tools/plugin/build.py --staged      the same, of what is staged (tools/plugin/pre-commit)
    python3 tools/plugin/build.py --commit X    the same, of commit X
        [--since R]                             and of every commit from R to X: the pre-push hook
                                                (tools/plugin/pre-push), R all zeros for a new branch,
                                                which pushes what no remote has

A check fails, naming the file, when a copy differs from its root file or is missing, or when
plugin/core/ holds a file the script does not write. Of the commits from R to X, only those that hold
the plugin's manifest are checked: commits made before the plugin existed have no copy to keep.
Exit 1 on a failure, 2 when git or a root file cannot be read, 0 otherwise. The root is the
repository's top folder, found with git.
"""

import os
import subprocess
import sys

FILES = ("WORKFLOW.md", "WORKFLOW-BACKGROUND.md", "CHANGES.md")
COPY = "plugin/core/"
MANIFEST = "plugin/.claude-plugin/plugin.json"
ZERO = "0" * 40
HINT = "run python3 tools/plugin/build.py and stage plugin/core/"


class GitError(Exception):
    pass


def git(root, *args):
    # git's own variables are kept: a temporary index (GIT_INDEX_FILE) from a hook is read as given.
    try:
        r = subprocess.run(["git", "-C", root, *args], capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise GitError(f"git {' '.join(args)}: {e}")
    if r.returncode:
        raise GitError(f"git {' '.join(args)}: {r.stderr.decode('utf-8', 'replace').strip()}")
    return r.stdout


def toplevel(where):
    return git(where, "rev-parse", "--show-toplevel").decode().strip()


def tracked(root, mode, sha):
    """The paths of the tree that mode reads: the index for work and staged, the commit's otherwise."""
    if mode == "commit":
        out = git(root, "ls-tree", "-r", "-z", "--name-only", sha)
    else:
        out = git(root, "ls-files", "-z")
    return {p for p in out.decode("utf-8", "replace").split("\0") if p}


def read(root, mode, sha, path, paths):
    """A file's bytes as the mode sees it, or None when it is not there."""
    if mode == "work":
        try:
            with open(os.path.join(root, path), "rb") as f:
                return f.read()
        except OSError:
            return None
    if path not in paths:
        return None
    return git(root, "cat-file", "blob", f"{sha}:{path}" if mode == "commit" else f":{path}")


def check(root, mode="work", sha=None):
    """The failures, one line each."""
    paths = tracked(root, mode, sha)
    fails = []
    for name in FILES:
        source = read(root, mode, sha, name, paths)
        copy = read(root, mode, sha, COPY + name, paths)
        if source is None:
            fails.append(f"{name} is missing, so {COPY}{name} cannot be checked")
        elif copy is None:
            fails.append(f"{COPY}{name} is missing: {HINT}")
        elif copy != source:
            fails.append(f"{COPY}{name} differs from {name}: {HINT}")
    if mode == "work":
        extra = set()
        top = os.path.join(root, COPY)
        for here, _, names in os.walk(top):
            extra |= {os.path.relpath(os.path.join(here, n), root).replace(os.sep, "/") for n in names}
    else:
        extra = {p for p in paths if p.startswith(COPY)}
    for path in sorted(extra - {COPY + n for n in FILES}):
        fails.append(f"{path} is not written by the build: plugin/core/ holds only {', '.join(FILES)}")
    return fails


def pushed(root, tip, since):
    """The failures of each commit from since to tip that holds the plugin, each named by its commit."""
    args = ["rev-list", tip, "--not", "--remotes"] if since == ZERO else ["rev-list", f"{since}..{tip}"]
    fails = []
    for sha in git(root, *args).decode().split():
        if MANIFEST in tracked(root, "commit", sha):
            fails += [f"commit {sha[:12]}: {line}" for line in check(root, "commit", sha)]
    return fails


def build(root):
    os.makedirs(os.path.join(root, COPY), exist_ok=True)
    for name in FILES:
        with open(os.path.join(root, name), "rb") as f:
            data = f.read()
        with open(os.path.join(root, COPY, name), "wb") as f:
            f.write(data)


def main(argv):
    try:
        root = toplevel(os.path.dirname(os.path.abspath(__file__)))
        if not argv:
            build(root)
            return 0
        if argv == ["--check"]:
            fails = check(root)
        elif argv == ["--staged"]:
            fails = check(root, "staged")
        elif len(argv) in (2, 4) and argv[0] == "--commit" and (len(argv) == 2 or argv[2] == "--since"):
            sha = git(root, "rev-parse", "--verify", "-q", argv[1] + "^{commit}").decode().strip()
            fails = check(root, "commit", sha) if len(argv) == 2 else pushed(root, sha, argv[3])
        else:
            print((__doc__ or "").strip(), file=sys.stderr)
            return 2
    except (GitError, OSError) as e:
        print(f"plugin build: {e}", file=sys.stderr)
        return 2
    for line in fails:
        print(f"plugin build: {line}", file=sys.stderr)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
