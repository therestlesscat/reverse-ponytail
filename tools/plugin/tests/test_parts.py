"""tools/test and tools/parts.py, this repository's full test run, as parts at once (#96): each case on made-up suites."""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
CASE = "import os, sys, time, unittest\nclass T(unittest.TestCase):\n"


class Parts(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.suite("one", test_many=CASE + "".join(f"    def test_{i}(self): open('ran', 'a').write('{i} ')\n" for i in range(23)))
        for name in ("test", "python", "parts.py"):
            if os.path.exists(os.path.join(ROOT, "tools", name)):
                shutil.copy(os.path.join(ROOT, "tools", name), os.path.join(self.root, "tools", name))

    def suite(self, tool, **files):
        folder = os.path.join(self.root, "tools", tool, "tests")
        os.makedirs(folder)
        for name, body in dict({"__init__": ""}, **files).items():
            with open(os.path.join(folder, name + ".py"), "w") as f:
                f.write(body)

    def run_it(self):
        r = subprocess.run(["sh", os.path.join(self.root, "tools", "test")], input="typed", stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, text=True, errors="replace", timeout=60)
        return r.returncode, r.stdout

    def fails(self, *said):
        code, out = self.run_it()
        self.assertEqual(code, 1, out)
        for words in said:
            self.assertIn(words, out)
        self.assertIn("\nFAILED: ", out)

    def test_every_suite_found_runs_each_test_once_and_the_counts_are_said(self):
        self.suite("two", test_a="print('imported')\n" + CASE +
                   "    def test_x(self): print('\\nRan 9 tests in 1s'); os.write(1, b'\\xff\\n')\n"
                   "    def test_y(self): self.assertEqual(sys.stdin.read(), '')\n"
                   "    @unittest.skip('no')\n    def test_z(self): pass\n"
                   "setattr(T, 'test_[y]', lambda self: None)\n",
                   test_b="from tests.test_a import T\n")
        code, out = self.run_it()
        self.assertEqual(code, 0, out)
        self.assertRegex(out, r"(?m)^Ran 27 of 27 tests of 2 suites, in 4 parts, \d+ at once, in \d+ seconds; skipped 1\.\nOK\n\Z")
        with open(os.path.join(self.root, "ran")) as f:
            self.assertEqual(sorted(map(int, f.read().split())), list(range(23)))

    def test_each_part_that_fails_fails_the_run_with_its_output_and_its_command(self):
        self.suite("two", test_a=CASE + "    def test_x(self): self.fail('the reason')\n",
                   test_b=CASE + "    def test_x(self): self.fail('another')\n")
        self.fails("== tools/two/tests/test_a.py: exit code 1\n", "AssertionError: the reason",
                   "AssertionError: another", "FAILED: 2 of 5 parts, 0 suites",
                   "PYTHONDONTWRITEBYTECODE=1 sh tools/python -u -m unittest discover -s tools/two/tests -t tools/two -p test_a.py "
                   "-k '*tests.test_a.T.test_x'\n")

    def test_a_file_that_cannot_be_imported_fails_the_run_and_is_shown(self):
        self.suite("two", test_a="import no_such_module\n", test_b=CASE + "    def test_x(self): pass\n")
        self.fails("No module named 'no_such_module'")

    def test_a_file_that_cannot_be_imported_only_as_it_is_listed_fails_the_run_and_is_shown(self):
        self.suite("two", test_a="import sys\nif '--list' in sys.argv: import no_such_module\n" + CASE +
                   "    def test_x(self): pass\n")
        self.fails("No module named 'no_such_module'")

    def test_a_suite_whose_package_cannot_be_imported_fails_the_run_and_is_shown(self):
        self.suite("two", __init__="import no_such_module\n", test_a=CASE + "    def test_x(self): pass\n")
        self.fails("No module named 'no_such_module'")

    def test_a_part_that_ends_early_with_exit_code_0_fails_the_run(self):
        self.suite("two", test_a=CASE + "    def test_x(self): pass\n    def test_y(self): os._exit(0)\n")
        self.fails("test_a.py: ran 0 tests, not the 2 it was given")

    def test_a_suite_with_no_tests_fails_the_run(self):
        self.suite("two")
        self.fails("== tools/two/tests: no tests found", "FAILED: 0 of 3 parts, 1 suites with no tests")

    @unittest.skipIf(len(getattr(os, "sched_getaffinity", lambda _: range(os.cpu_count() or 1))(0)) == 1, "needs two processors")
    def test_parts_run_at_the_same_time(self):
        wait = CASE + ("    def test_x(self):\n        open('{0}', 'w').close(); end = time.time() + 20\n"
                       "        while not os.path.exists('{1}'): self.assertLess(time.time(), end); time.sleep(0.05)\n")
        self.suite("two", test_a=wait.format("a", "b"), test_b=wait.format("b", "a"))
        code, out = self.run_it()
        self.assertEqual(code, 0, out)

    def test_a_part_still_running_at_the_limit_is_stopped_and_shown_before_the_whole_run_is(self):
        self.suite("two", test_a=CASE + "    def test_x(self): print('begun'); time.sleep(40)\n")
        path = os.path.join(self.root, "tools", "parts.py")
        with open(path) as f:
            code = f.read()
        with open(path, "w") as f:
            f.write(re.sub(r"(SIZE, LIMIT = \d+), \d+", r"\1, 5", code))
        start = time.monotonic()
        self.fails("test_a.py: not finished 5 seconds after the start, and stopped\n", "begun", "FAILED: 1 of 4 parts")
        self.assertLess(time.monotonic() - start, 30)
        spec = importlib.util.spec_from_file_location("parts", os.path.join(ROOT, "tools", "parts.py"))
        parts = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(parts)
        part = os.path.join(self.root, "tools", "two", "tests"), "test_a", ["tests.test_a.T.test_x"]
        self.assertIn("not finished", parts.run(part, time.monotonic() + 1)[0], "a part that starts late has only what is left")
        with open(os.path.join(ROOT, ".reverse-ponytail", "settings.json")) as f:
            whole = json.load(f)["adapters"]["testrun"]["timeout"]
        self.assertTrue(whole - 60 <= parts.LIMIT <= whole - 20, f"{parts.LIMIT} seconds, of the whole run's {whole}")


if __name__ == "__main__":
    unittest.main()
