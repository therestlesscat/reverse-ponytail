"""The plugin's version and the core's (#59, #61): each is <major>.<minor>.<patch>.<count>, the count being
the number of commits the repository holds with the commit itself.

    python3 tools/plugin/version.py --staged                what is staged (tools/plugin/pre-commit)
    python3 tools/plugin/version.py --commit X [--since R]  commit X, and every commit from R to X: the
                                                            pre-push hook (tools/plugin/pre-push), R all
                                                            zeros for a new branch

A commit fails, naming what it expected, when:

    1. it changes the core's version line, and that line's first three numbers are not raised over the
       core's and the plugin's before it (but for the first stamp of a three-number line with its count),
       the line is not those three numbers and the commit's count, or CHANGES.md's first section is not
       headed with it;
    2. it changes a path under plugin/core/ or plugin/adapters/, and not the core's version line;
    3. it changes a path under plugin/, and the manifest's version is not the core's, where it changes that
       too, or else its three numbers are not raised or its fourth is not the commit's count; or the manifest
       is gone, or not valid JSON. A commit whose count is under RAISED was made when only a change to the
       core raised them: there the manifest's version is the core's three numbers and the count;
    4. the template's Core: line (plugin/templates/WORKFLOW.md) does not name the core's version; a
       repository with no template is not asked for one;
    5. plugin/core/ holds anything but the core's four files, as each install takes the whole folder (#64);
    6. one of the four is at the repository's root where the commit's first parent had none there: the
       core is kept in plugin/core/ alone (#64). Commits older than that rightly hold them at the root;
    7. the first line of plugin/core/LOOP.md does not name the core's version (#94).

A commit whose first parent has no manifest or one in the old form (0.1.0-dev.N, or no version), and
whose own manifest is in the old form too, was made before the new form, and is not checked. Exit 1 on a
failure, 2 when git cannot be read or the repository is shallow, 0 otherwise.
"""

import json
import os
import re
import subprocess
import sys

MANIFEST = "plugin/.claude-plugin/plugin.json"
CORE = "plugin/core/WORKFLOW.md"
CHANGES = "plugin/core/CHANGES.md"
LOOP = "plugin/core/LOOP.md"
FOLDER = "plugin/core/"
NAMES = ("LOOP.md", "WORKFLOW.md", "WORKFLOW-BACKGROUND.md", "CHANGES.md")
TEMPLATE = "plugin/templates/WORKFLOW.md"
CORE_FILES = (FOLDER, "plugin/adapters/")
RAISED = 153  # the first count at which any change to the plugin raises its three numbers (#94)
ZERO = "0" * 40
LINE = re.compile(r"^<!-- (?:assent|reverse-ponytail) core ([0-9]+(?:\.[0-9]+)*) -->$")
HEADING = re.compile(r"^## (\S+)", re.M)
CORE_LINE = re.compile(r"^Core: ([0-9][0-9.]*[0-9]),", re.M)
MISSING, INVALID = object(), object()
AMEND = "; if this is an amend, it counts one too many: undo the commit it amends with git reset --soft HEAD~1, then git commit"
REORDER = "; set it again where the commit now stands, as a rebase or a reorder moves its count"


class GitError(Exception):
    pass


def git(root, *args, ok=False):
    """git's output; with ok, None where git fails instead of raising."""
    try:
        r = subprocess.run(["git", "-C", root, *args], capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise GitError(f"git {' '.join(args)}: {e}")
    if r.returncode:
        if ok:
            return None
        raise GitError(f"git {' '.join(args)}: {r.stderr.decode('utf-8', 'replace').strip()}")
    return r.stdout.decode("utf-8", "replace")


def state(root, rev):
    """(core version, CHANGES.md's first heading, manifest version, the core's text after its first line,
    the template's Core: version, the paths in plugin/core/ that are none of the core's four files, those of
    the four at the root, LOOP.md's version) as `rev` holds them, `rev` being a commit, or ":" for the index. The
    manifest's version is MISSING with no manifest, INVALID when it is not JSON; the template's is MISSING
    with no template, None when it has no Core: line."""
    names = (FOLDER, MANIFEST, TEMPLATE) + NAMES
    listed = set(paths(git(root, "ls-files", "-z", "--", *names) if rev == ":"
                       else git(root, "ls-tree", "-r", "--name-only", "-z", rev, "--", *names)))

    def blob(path):
        if path not in listed:
            return None  # not in the tree; a git that fails raises instead
        return git(root, "cat-file", "blob", (":" if rev == ":" else rev + ":") + path)
    core, changes, manifest, template = blob(CORE), blob(CHANGES), blob(MANIFEST), blob(TEMPLATE)
    first, _, rest = (core or "").partition("\n")
    line = LINE.match(first.rstrip("\r"))
    heading = HEADING.search(changes or "")
    if manifest is None:
        version = MISSING
    else:
        try:
            value = json.loads(manifest)
            version = value.get("version") if isinstance(value, dict) else INVALID
        except ValueError:
            version = INVALID
    pinned = CORE_LINE.search(template) if template is not None else None
    return (line.group(1) if line else None, heading.group(1) if heading else None, version, rest,
            MISSING if template is None else pinned.group(1) if pinned else None,
            sorted(p for p in listed if p.startswith(FOLDER) and p[len(FOLDER):] not in NAMES),
            [p for p in NAMES if p in listed], loop_version(blob(LOOP)))


def loop_version(text):
    """The version on LOOP.md's first line, None with no such line, MISSING with no file."""
    if text is None:
        return MISSING
    m = LINE.match(text.partition("\n")[0].rstrip("\r"))
    return m.group(1) if m else None


def old(version):
    return version is MISSING or version is None or (isinstance(version, str) and "-dev." in version)


def four(version):
    """Whether it is a version in the form <major>.<minor>.<patch>.<count>."""
    return isinstance(version, str) and re.fullmatch(r"[0-9]+(\.[0-9]+){3}", version) is not None


def three(version):
    return [int(n) for n in version.split(".")[:3]]


def failures(now, before, count, changed, hint=""):
    """The failures of one commit: `now` and `before` are state() of it and of its first parent (None for
    a commit with none), `count` its count, `changed` the paths under plugin/ it changes."""
    core, heading, manifest, rest, pinned, strays, at_root, loop = now
    if old(manifest) and (before is None or old(before[2])):
        return []
    if manifest is INVALID:
        return [f"{MANIFEST} is not valid JSON"]
    if manifest is MISSING:
        return [f"{MANIFEST} is gone: a commit after the switch keeps the plugin's manifest"]
    fails = [f"{p} is none of the core's files: {FOLDER} holds {', '.join(NAMES)} alone, as each install takes "
             f"the whole folder" for p in strays]
    fails += [f"{p} is at the repository's root: the core is kept in {FOLDER} alone, so the change goes in {FOLDER}{p}"
              for p in at_root if not before or p not in before[6]]
    if core is None:
        return fails + [f"{CORE} is missing or has no core version line, so {MANIFEST}'s version cannot be checked"]
    want = ".".join(str(n) for n in three(core)) + f".{count}"
    was = before[0] if before else None
    if core != was:
        # The first stamp (#61): the switch commit alone, with no other change to the core's text.
        stamp = (was and len(was.split(".")) == 3 and three(was) == three(core) and old(before[2])
                 and rest == before[3])
        last = max([v for v in (was, before[2]) if four(v)], key=three, default=was) if before else None
        if last and three(core) <= three(last) and not stamp:
            fails.append(f"the core's version line is {core}, its first three numbers not raised from {last}")
        if core != want:
            fails.append(f"the core's version line is {core}: a commit that changes it writes the core's three "
                         f"numbers and its count, {want}")
        if heading != core:
            fails.append(f"{CHANGES}'s first section is headed {heading}, not the core's version, {core}")
    elif any(p.startswith(CORE_FILES) for p in changed):
        fails.append(f"this commit changes {', '.join(p for p in changed if p.startswith(CORE_FILES))}, and not "
                     f"the core's version line: a change to the core's files raises it")
    if pinned is not MISSING and pinned != core:
        fails.append(f"{TEMPLATE}'s Core: line names {pinned}, not the core's version, {core}" if pinned
                     else f"{TEMPLATE} has no Core: line naming the core's version, {core}")
    if loop is not MISSING and loop != core:
        fails.append(f"{LOOP}'s version line is {loop}, not the core's version, {core}")
    if changed and core == was and count >= RAISED and four(before[2]):
        major, minor, patch = three(before[2])
        if not (four(manifest) and three(manifest) > [major, minor, patch] and manifest.endswith(f".{count}")):
            fails.append(f"{MANIFEST}'s version is {manifest}: this commit changes the plugin, so its three numbers are raised "
                         f"from {before[2]} and its fourth is {count}, as in {major}.{minor}.{patch + 1}.{count}" + hint)
    elif changed and manifest != want:
        fails.append(f"{MANIFEST}'s version is {manifest}: this commit changes the plugin, so it is {want}" + hint)
    return fails


def paths(out):
    """The paths of a -z listing: NUL-separated, so a name git would quote is read as it is."""
    return [p for p in (out or "").split("\0") if p]


def shallow(root):
    if (git(root, "rev-parse", "--is-shallow-repository") or "").strip() == "true":
        raise GitError("this repository is a shallow clone, so its commit count is not the repository's")


def merging(root):
    """The commits a staged merge brings in: every line of MERGE_HEAD, which holds one for each branch of
    an octopus merge, where rev-parse reads the first alone."""
    path = (git(root, "rev-parse", "--git-path", "MERGE_HEAD") or "").strip()
    try:
        with open(os.path.join(root, path), encoding="utf-8") as f:
            return f.read().split()
    except FileNotFoundError:
        return []
    except OSError as e:
        raise GitError(f"{path}: {e}")


def staged(root):
    shallow(root)
    head = (git(root, "rev-parse", "--verify", "-q", "HEAD", ok=True) or "").strip() or None
    merged = merging(root)
    tips = ([head] if head else []) + merged
    count = (int(git(root, "rev-list", "--count", *tips) or 0) if tips else 0) + 1
    if head:
        changed = git(root, "diff", "--cached", "--name-only", "--no-renames", "-z", head, "--", "plugin/")
    else:
        changed = git(root, "ls-files", "-z", "--", "plugin/")
    # A merge in progress is no amend: undoing HEAD would drop the merge, so it gets no hint.
    return failures(state(root, ":"), state(root, head) if head else None, count, paths(changed),
                    "" if merged else AMEND)


def judged(root, sha, states):
    """One commit's failures; `states` keeps each commit's state(), as a pushed commit is the next one's
    parent."""
    def read(rev):
        if rev not in states:
            states[rev] = state(root, rev)
        return states[rev]
    parent = (git(root, "rev-parse", "--verify", "-q", sha + "^", ok=True) or "").strip() or None
    count = int(git(root, "rev-list", "--count", sha) or 0)
    if parent:
        changed = git(root, "diff", "--name-only", "--no-renames", "-z", parent, sha, "--", "plugin/")
    else:
        changed = git(root, "ls-tree", "-r", "--name-only", "-z", sha, "--", "plugin/")
    return failures(read(sha), read(parent) if parent else None, count, paths(changed), REORDER)


def commit(root, sha):
    shallow(root)
    return judged(root, sha, {})


def pushed(root, tip, since):
    """The failures of each commit from since to tip, each named by its commit; since all zeros for a new
    branch, which pushes what no remote has."""
    shallow(root)
    args = ["rev-list", tip, "--not", "--remotes"] if since == ZERO else ["rev-list", f"{since}..{tip}"]
    states = {}
    return [f"commit {c[:12]}: {line}" for c in (git(root, *args) or "").split()
            for line in judged(root, c, states)]


def main(argv):
    try:
        root = (git(os.path.dirname(os.path.abspath(__file__)), "rev-parse", "--show-toplevel") or "").strip()
        if argv == ["--staged"]:
            fails = staged(root)
        elif len(argv) in (2, 4) and argv[0] == "--commit" and (len(argv) == 2 or argv[2] == "--since"):
            sha = (git(root, "rev-parse", "--verify", "-q", argv[1] + "^{commit}") or "").strip()
            fails = commit(root, sha) if len(argv) == 2 else pushed(root, sha, argv[3])
        else:
            print((__doc__ or "").strip(), file=sys.stderr)
            return 2
    except GitError as e:
        print(f"version: {e}", file=sys.stderr)
        return 2
    for line in fails:
        print(f"version: {line}", file=sys.stderr)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
