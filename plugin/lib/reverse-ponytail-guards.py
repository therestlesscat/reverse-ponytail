#!/usr/bin/env python3
"""The guard command (#25, part 3): the guards setup writes, worked out from the project's settings.

    reverse-ponytail-guards show
    reverse-ponytail-guards write <file>
    reverse-ponytail-guards write git-hooks [--shared]
    reverse-ponytail-guards check

Run in the project: its root is the top folder git finds there. `show` prints, for each guard file,
the rules `write` would add and those of its own it would remove, and writes nothing. `write` writes
the one file named, as `show` said, keeping every other key and rule of the file; setup runs it on
the owner's yes. `write git-hooks` installs git's commit-msg and pre-push hooks where git reads hooks,
moving a hook of another program's to name.chained and running it after ours; where that folder serves
more than this project, it installs only with `--shared`, the owner's yes to that. `check` says, for each guard file, whether it holds what the settings call for,
naming each rule missing and each of its own rules the settings no longer call for. Exit 1 on a
failure, 2 when git finds no project here or the command is
not one it knows, 0 otherwise. In Claude Code it is run by its name; in Codex as
`sh "<plugin>/bin/reverse-ponytail-guards"`, and on Windows as `powershell -NoProfile -ExecutionPolicy Bypass
-File "<plugin>/hooks/run.ps1" reverse-ponytail-guards`: each runs this program with the Python the
launcher finds (#17).
"""

import os
import subprocess
import sys

sys.dont_write_bytecode = True  # the plugin's folder is no place for a cache
PLUGIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PLUGIN, "lib"))
import guards  # noqa: E402


def top():
    try:
        r = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"guards: git: {e}", file=sys.stderr)
        return None
    if r.returncode:
        print(f"guards: no git project here: {r.stderr.strip()}", file=sys.stderr)
        return None
    return r.stdout.strip()


def main(argv):
    shared = argv == ["write", "git-hooks", "--shared"]
    if argv not in (["check"], ["show"]) and not (len(argv) == 2 and argv[0] == "write") and not shared:
        print((__doc__ or "").strip(), file=sys.stderr)
        return 2
    root = top()
    if root is None:
        return 2
    if argv[0] == "show":
        lines, bad = guards.show(root)
        for line in lines:
            print(line)
        return 1 if bad else 0
    if argv[0] == "write":
        message, ok = guards.write(root, argv[1], shared=shared)
        print(message)
        return 0 if ok else 1
    fails = guards.check(root)
    for line in fails:
        print(line)
    print(f"guards check: {len(fails)} failures", file=sys.stderr)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
