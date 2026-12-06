#!/usr/bin/env python3
"""The settings check (#24, part 4): a project's .reverse-ponytail/settings.json, and its
settings.local.json if there is one, against the plugin's key table.

    check-settings                                in Claude Code, by its name
    sh <plugin>/bin/check-settings                in Codex
    powershell -NoProfile -ExecutionPolicy Bypass -File <plugin>/hooks/run.ps1 check-settings
                                              on Windows

Run in the project: its root is the top folder git finds there. It fails, naming the file and the
key, on a key the table does not know, a required key missing from the merged result, a value of
the wrong kind, an adapter name the plugin carries no text for, and a file that is not valid JSON.
On none, it prints the merged settings. Exit 1 on a failure, 2 when git finds no project here,
0 otherwise.
"""

import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True  # the plugin's folder is no place for a cache
PLUGIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PLUGIN, "lib"))
import settings  # noqa: E402


def main(argv):
    if argv:
        print((__doc__ or "").strip(), file=sys.stderr)
        return 2
    try:
        r = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"settings check: git: {e}", file=sys.stderr)
        return 2
    if r.returncode:
        print(f"settings check: no git project here: {r.stderr.strip()}", file=sys.stderr)
        return 2
    merged, fails = settings.check(r.stdout.strip(), PLUGIN)
    for line in fails:
        print(line)
    if merged is not None:
        print(json.dumps(merged, indent=2))
    print(f"settings check: {len(fails)} failures", file=sys.stderr)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
