"""tools/python, which picks the Python this repository's checks and tests run in (#49)."""
import os
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
CALLERS = ("tools/test", "tools/retention/pre-commit", "tools/retention/commit-msg", "tools/retention/pre-push",
           "tools/plugin/pre-commit", "tools/plugin/pre-push")


class Python(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def stand_in(self, name, version):
        """A Python that says it is `version`; run for anything but that, it prints its name and arguments and exits 7."""
        path = os.path.join(self.tmp.name, name)
        with open(path, "w") as f:
            f.write(f"#!/bin/sh\nif [ \"$1\" = -c ]; then exec '{sys.executable}' -c 'import sys; sys.version_info = {version}; "
                    f"exec(sys.argv[1])' \"$2\"; fi\nprintf '%s\\n' {name} \"$@\"\nexit 7\n")
        os.chmod(path, 0o755)

    def run_it(self):
        return subprocess.run(["/bin/sh", os.path.join(ROOT, "tools/python"), "check.py", "a b"], capture_output=True,
                              text=True, timeout=60, env={"PATH": self.tmp.name})

    def test_3_15_3_and_one_before_3_8_are_passed_over(self):
        self.stand_in("python3.12", (3, 12, 3))
        for version in ((3, 15, 3), (3, 7, 17)):
            with self.subTest(version=version):
                self.stand_in("python3", version)
                r = self.run_it()
                self.assertEqual((r.returncode, r.stdout, r.stderr), (7, "python3.12\ncheck.py\na b\n", ""))

    def test_the_newest_of_the_others_is_used(self):
        self.stand_in("python3", (3, 15, 3))
        for minor in range(8, 15):
            with self.subTest(minor=minor):
                self.stand_in(f"python3.{minor}", (3, minor, 1))
                self.assertEqual(self.run_it().stdout, f"python3.{minor}\ncheck.py\na b\n")

    def test_any_other_python3_is_used(self):
        self.stand_in("python3.12", (3, 12, 3))
        for version in ((3, 15, 2), (3, 15, 4), (3, 16, 0), (3, 8, 20)):
            with self.subTest(version=version):
                self.stand_in("python3", version)
                self.assertEqual(self.run_it().stdout, "python3\ncheck.py\na b\n")

    def test_only_3_15_3_runs_and_says_so(self):
        self.stand_in("python3", (3, 15, 3))
        r = self.run_it()
        self.assertEqual((r.returncode, r.stdout), (7, "python3\ncheck.py\na b\n"))
        self.assertIn("found no Python 3.8 or newer, or only 3.15.3", r.stderr)

    def test_each_hook_and_the_full_test_run_use_it(self):
        for path in CALLERS:
            with self.subTest(path=path), open(os.path.join(ROOT, path)) as f:
                code = "".join(line for line in f if not line.startswith("#"))
                self.assertIn("sh tools/python ", code)
                self.assertIsNone(re.search(r"\bpython3\b", code))


if __name__ == "__main__":
    unittest.main()
