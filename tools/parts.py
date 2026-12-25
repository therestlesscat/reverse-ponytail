"""Runs the test suites in the folders it is given, as parts at once, for tools/test (#96).

    sh tools/python tools/parts.py <folder>...

Each test file's tests are dealt out, one by one, to parts of at most SIZE, so that slow ones that follow each other
are spread. Each part runs in a Python of its own, as many at once as there are processors. Fails when a folder has no
tests, or when a part fails, is still running LIMIT seconds after the start, or runs another number of tests than it
was given. It prints when all is done, so LIMIT is under the time the whole run is given, adapters.testrun.timeout."""
import concurrent.futures
import contextlib
import glob
import os
import re
import shlex
import subprocess
import sys
import tempfile
import time
import unittest

SIZE, LIMIT = 10, 270


def ids(tests):
    for test in tests:
        if isinstance(test, unittest.TestSuite):
            yield from ids(test)
        else:
            yield test.id()


def listed(folder):
    """The ids of a folder's tests, found in a Python of their own, as each tool's package is named `tests`."""
    r = subprocess.run([sys.executable, __file__, "--list", folder], stdout=subprocess.PIPE, text=True, timeout=LIMIT, check=True)
    return list(dict.fromkeys(r.stdout.split()))


def cut(folder, names):
    """The folder's tests as parts: (folder, test file, ids). A file that cannot be imported is one test, which fails."""
    files = {}
    for name in names:
        file = re.search(r"\btests\.(\w+)", name)
        files.setdefault(file[1] if file else "test*", []).append(name)
    parts = []
    for file, found in files.items():
        count = -(-len(found) // SIZE)
        parts += [(folder, file, found[i::count]) for i in range(count)]
    return parts


def run(part, end):
    """A part's outcome: what is wrong with it, or "", then its command, its output, and the tests it ran and skipped."""
    folder, file, names = part
    command = ["-u", "-m", "unittest", "discover", "-s", folder, "-t", os.path.dirname(folder), "-p", f"{file}.py"]
    command += [a for name in names for a in ("-k", f"*{glob.escape(name)}")]
    with tempfile.TemporaryFile() as f:
        try:
            code = subprocess.run([sys.executable, *command], stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT,
                                  timeout=end - time.monotonic()).returncode
            wrong = f"exit code {code}" if code else ""
        except subprocess.TimeoutExpired:
            wrong = f"not finished {LIMIT} seconds after the start, and stopped"
        f.seek(0)
        out = f.read().decode(errors="replace")
    ran, skipped = (int((re.findall(p, out, re.M) or [0])[-1]) for p in (r"^Ran (\d+) tests? in ", r"skipped=(\d+)"))
    if not wrong and ran != len(names):
        wrong = f"ran {ran} tests, not the {len(names)} it was given"
    return wrong, "PYTHONDONTWRITEBYTECODE=1 sh tools/python " + shlex.join(command), out, ran, skipped


def main(folders):
    start = time.monotonic()
    at_once = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count() or 1
    with concurrent.futures.ThreadPoolExecutor(at_once) as pool:
        found = dict(zip(folders, pool.map(listed, folders)))
        parts = [part for folder in folders for part in cut(folder, found[folder])]
        done = list(pool.map(run, parts, [start + LIMIT] * len(parts)))
    empty = [folder for folder in folders if not found[folder]]
    for folder in empty:
        print(f"== {folder}: no tests found")
    failed = [(part, outcome) for part, outcome in zip(parts, done) if outcome[0]]
    for (folder, file, _), (wrong, command, out, *_) in failed:
        print(f"== {folder}/{file}.py: {wrong}\n{out}\nThis part on its own: {command}\n")
    print(f"Ran {sum(o[3] for o in done)} of {sum(map(len, found.values()))} tests of {len(folders)} suites, in {len(parts)} parts, "
          f"{at_once} at once, in {time.monotonic() - start:.0f} seconds; skipped {sum(o[4] for o in done)}.")
    print(f"FAILED: {len(failed)} of {len(parts)} parts, {len(empty)} suites with no tests" if failed or empty else "OK")
    return 1 if failed or empty else 0


if __name__ == "__main__":
    if sys.argv[1] == "--list":
        with contextlib.redirect_stdout(sys.stderr):  # what a test file prints as it is imported is no test's name
            names = list(ids(unittest.defaultTestLoader.discover(sys.argv[2], top_level_dir=os.path.dirname(sys.argv[2]))))
            print(end="".join(unittest.defaultTestLoader.errors))  # said here, as the file may be imported well in its part
        print("\n".join(names))
    else:
        sys.exit(main(sys.argv[1:]))
