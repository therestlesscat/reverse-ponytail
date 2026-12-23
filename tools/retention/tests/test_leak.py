"""The leak check and the hooks (#2's plan, commit 0f): checks 1 to 5."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest

import split
from tests.repos import GIT, SOURCE_ONE, SOURCE_TWO, Repos, git
from tests.test_check import BACKGROUNDS, CORE, DRAFT

ONE = SOURCE_ONE + """- **2.1 Long.** The owner wrote "the gauge must be read before the lid is opened" once.
- **2.1 Short.** The owner answered "ar all", then "y".
- **2.1 Shared.** The owner said "keep it whole" here.
- **2.1 Edges.** The owner wrote "bench, gauge, card and lid" and "the card goes in the tray" and "the tray is labelled".
"""
TWO = SOURCE_TWO + """
## 2. More

- **2.1** The answer named "keep it whole" is a term.
- **2.2** The label "the tray is labelled" is printed.
"""
FOUR = "aa.step.2.background.1.s2"      # "keep the bench dry"
LONG = "aa.step.2.background.2.s2"      # ten words
SHORT = "aa.step.2.background.3.s2"     # "ar all", then "y"
SHARED = "aa.step.2.background.4.s2"    # "keep it whole", a term in two
TERM = "bb.rule.2.1.s1"
EDGES = "aa.step.2.background.5.s2"     # five words, six words, and three words a label in two
LABEL = "bb.rule.2.2.s1"
LONG_WORDS = "the gauge must be read before the lid is opened"
TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class LeakCase(unittest.TestCase):
    def setUp(self):
        self.repos = Repos(ONE, TWO)
        self.repos.write("plugin/core/WORKFLOW.md", CORE)
        self.repos.write("plugin/core/WORKFLOW-BACKGROUND.md", BACKGROUNDS)
        self.repos.write("drafts/one/WORKFLOW.md", DRAFT)
        self.repos.new_ledgers()
        for key, kinds in ((FOUR, ["owner"]), (LONG, ["owner"]), (SHORT, ["owner", "owner"]),
                           (SHARED, ["owner"]), (TERM, ["term"]), (EDGES, ["owner", "owner", "owner"]),
                           (LABEL, ["label"])):
            self.repos.set(key, kinds=kinds)
        self.repos.stage(".")
        self.lines = {p.key: p.line for name in ("one", "two") for p in split.load(name, self.repos.root)[0]}

    def tearDown(self):
        self.repos.close()

    def put(self, path, text):
        self.repos.write(path, text)
        self.repos.stage(path)

    def check(self, *argv):
        return self.repos.check(*argv)

    def assertLeak(self, key, where, *argv):
        code, out = self.check(*argv)
        self.assertEqual(code, 1, out)
        self.assertIn(f"{key} (aa.line.{self.lines[key]}): owner quote 1 found in {where}", out)
        return out

    def assertClean(self, *argv):
        code, out = self.check(*argv)
        self.assertEqual(code, 0, out)
        return out


class FilesAndOutcomes(LeakCase):
    def test_the_marked_ledgers_pass(self):
        out = self.assertClean()
        self.assertNotIn("found in", out)

    # Check 1.
    def test_a_long_quote_copied_wrapped_cased_or_in_part(self):
        cases = {
            "as it is": f'Notes.\n\nShe wrote "{LONG_WORDS}".\n',
            "wrapped": "Notes.\n\nThe gauge must be read\nbefore the lid is opened.\n",
            "cased and punctuated": "Notes.\n\nTHE GAUGE, MUST BE - READ BEFORE THE LID.\n",
            "a six-word run": "Notes.\n\nas said: must be read before the lid, it was\n",
        }
        for name, text in cases.items():
            with self.subTest(name):
                self.put("notes.md", text)
                self.assertLeak(LONG, "notes.md:3")
        self.put("notes.md", "Notes.\n\nmust be read before the lid\n")
        self.assertLeak(LONG, "notes.md:3")
        self.put("notes.md", "Notes.\n\nmust be read before the\n")
        self.assertClean()

    def test_a_leak_names_its_file_and_line_never_the_words(self):
        self.put("docs/a.txt", f"one\ntwo\n{LONG_WORDS}\n")
        out = self.assertLeak(LONG, "docs/a.txt:3")
        self.assertNotIn(LONG_WORDS, out)

    def test_five_and_six_words_at_their_edges(self):
        self.put("notes.md", "Notes.\n\nBench gauge card\nand lid.\n")
        out = self.assertLeak(EDGES, "notes.md:3")
        self.put("notes.md", "Notes.\n\nbench, gauge, card and\n")
        self.assertClean()
        self.put("notes.md", "Notes.\n\nThe card goes\nin the tray.\n")
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn(f"{EDGES} (aa.line.{self.lines[EDGES]}): owner quote 2 found in notes.md:3", out)
        self.put("notes.md", "Notes.\n\nThe card goes in the\n")
        self.assertClean()

    def test_each_quote_has_its_own_kind_and_each_file_its_own_hit(self):
        self.repos.set(EDGES, kinds=["term", "owner", "owner"])
        self.repos.stage(".")
        self.put("a.md", "bench gauge card and lid\n")
        self.put("b.md", "the card goes in the tray\n")
        self.put("c.md", "the card goes in the tray\n")
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertNotIn("found in a.md", out)
        self.assertIn("owner quote 2 found in b.md:1", out)
        self.assertIn("owner quote 2 found in c.md:1", out)
        self.assertIn(f"reading list: {EDGES} quote 3\n", out)

    def test_binary_files_and_a_submodule_entry(self):
        data = b"\x89PNG\xff\xfe " + b"keep the bench dry" + b" \x00\xff"
        with open(os.path.join(self.repos.root, "img.bin"), "wb") as f:
            f.write(data)
        self.repos.stage("img.bin")
        git(self.repos.root, "update-index", "--add", "--cacheinfo", f"160000,{'1' * 40},sub")
        self.assertLeak(FOUR, "img.bin:1")
        self.assertLeak(FOUR, "img.bin:1", "--staged")
        self.repos.commit()
        self.assertLeak(FOUR, "img.bin:1", "--commit", "HEAD")

    def test_an_untracked_file_is_not_scanned(self):
        self.repos.write("loose.md", LONG_WORDS)
        self.assertClean()

    # Check 2.
    def test_a_piece_holding_an_owner_quote_cannot_be_reworded(self):
        for outcome, fields in (("reworded", dict(target="rule.drybench", why="w")),
                                ("kept", dict(target="rule.drybench")),
                                ("made general", dict(target="rule.drybench", why="w", detail="setting.benchmat"))):
            with self.subTest(outcome):
                self.repos.set(LONG, outcome=outcome, **fields)
                self.repos.stage(".")
                code, out = self.check()
                self.assertEqual(code, 1, out)
                self.assertIn(f"{LONG} (aa.line.{self.lines[LONG]}): holds owner quote 1, so it cannot be {outcome}", out)
        for outcome, fields in (("converted", dict(target="rule.drybench", why="w")),
                                ("dropped", dict(answer="#2, round 1"))):
            with self.subTest(outcome):
                self.repos.set(LONG, outcome=outcome, detail=None, **fields)
                self.repos.stage(".")
                self.assertClean()

    # Check 3.
    def test_short_and_shared_quotes_are_on_the_reading_list(self):
        self.put("notes.md", 'The answer was "ar all", then "y". Keep it whole.\n')
        out = self.assertClean()
        for entry in (f"{SHORT} quote 1", f"{SHORT} quote 2", f"{SHARED} quote 1", f"{EDGES} quote 3"):
            self.assertIn(f"reading list: {entry}\n", out)
        self.assertNotIn("ar all", out)
        self.assertNotIn("keep it whole", out.casefold())

    def test_a_four_word_quote_is_matched_whole(self):
        self.put("notes.md", "Notes.\n\nKeep the bench, dry.\n")
        self.assertLeak(FOUR, "notes.md:3")
        self.put("notes.md", "Notes.\n\nKeep the bench clean.\n")
        self.assertClean()

    # Check 4.
    def test_a_ledger_why_and_a_test_file_are_scanned(self):
        self.repos.set("aa.rule.1.1.s1", outcome="reworded", target="rule.drybench", why="as asked: keep the bench dry")
        self.repos.stage(".")
        self.assertLeak(FOUR, f"{self.repos.ledger_path('one')}:")
        self.repos.set("aa.rule.1.1.s1", outcome="pending", target=None, why=None)
        self.repos.stage(".")
        self.put("tools/retention/tests/fixture.py", 'TEXT = "keep the bench dry"\n')
        self.assertLeak(FOUR, "tools/retention/tests/fixture.py:1")

    def test_the_release_fails_on_a_leak(self):
        self.put("notes.md", LONG_WORDS)
        out = self.assertLeak(LONG, "notes.md:1", "--staged", "--release")
        self.assertIn("pending at the release", out)

    def test_staged_reads_the_index(self):
        self.put("notes.md", LONG_WORDS)
        self.repos.write("notes.md", "clean\n")
        self.assertLeak(LONG, "notes.md:1", "--staged")
        self.assertClean()


class Messages(LeakCase):
    def message(self, text):
        path = os.path.join(self.repos.tmp.name, "MSG")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def test_a_message_holding_an_owner_quote(self):
        self.assertLeak(FOUR, "the commit message:3", "--message", self.message("Add it\n\nso: keep the bench dry.\n"))
        self.assertClean("--message", self.message("Add it\n\nThe bench is kept dry.\n"))

    def test_a_verbose_message_is_read_as_git_commits_it(self):
        text = ("Remove it\n\n# Please enter the commit message: keep the bench dry\n"
                "# ------------------------ >8 ------------------------\n"
                "# Do not modify or remove the line above.\ndiff --git a/notes.md b/notes.md\n-keep the bench dry\n+clean\n")
        self.assertClean("--message", self.message(text))
        self.assertLeak(FOUR, "the commit message:5", "--message", self.message(text.replace("+clean", "+x").replace(
            "# Do not modify", "Not a comment: keep the bench dry\n# Do not modify").replace("# ---", "#---", 1)))

    def test_a_message_is_read_against_the_staged_ledgers(self):
        path = self.message("Add it\n\nso: keep the bench dry.\n")
        self.repos.set(FOUR, kinds=["term"])
        self.assertLeak(FOUR, "the commit message:3", "--message", path)
        self.repos.stage(".")
        self.assertClean("--message", path)

    def test_a_commit_and_the_commits_pushed_before_it(self):
        self.repos.commit()
        self.put("notes.md", LONG_WORDS)
        git(self.repos.root, "commit", "-q", "-m", "one")
        self.put("notes.md", "clean\n")
        git(self.repos.root, "commit", "-q", "-m", "two\n\nkeep the bench dry")
        self.put("notes.md", "clean again\n")
        git(self.repos.root, "commit", "-q", "-m", "three")
        tip, base = (git(self.repos.root, "rev-parse", r).strip() for r in ("HEAD", "HEAD~3"))
        self.assertClean("--commit", tip)
        out = self.check("--commit", tip, "--since", base)[1]
        one, two = (git(self.repos.root, "rev-parse", f"HEAD~{n}").strip()[:12] for n in (2, 1))
        self.assertIn(f"owner quote 1 found in notes.md in {one}:1", out)
        self.assertIn(f"owner quote 1 found in the message of {two}:3", out)
        self.assertLeak(FOUR, f"the message of {two[:12]}:3", "--commit", "HEAD~1")

    def test_a_range_that_cannot_be_listed(self):
        self.repos.commit()
        code, out = self.check("--commit", "HEAD", "--since", "1" * 40)
        self.assertEqual(code, 1, out)
        self.assertIn("--since: cannot list the commits", out)


HOOK_PUSH = """#!/bin/sh
zero=0000000000000000000000000000000000000000
status=0
while read -r local_ref local_sha remote_ref remote_sha; do
    [ "$local_sha" = "$zero" ] && continue
    sh tools/retention/pre-push "$local_sha" "$remote_sha" </dev/null || status=1
done
exit $status
"""


class Hooks(LeakCase):
    """Check 5: a throwaway repository with all three hooks installed, and a throwaway remote."""

    def setUp(self):
        super().setUp()
        root = self.repos.root
        os.makedirs(os.path.join(root, "tools", "retention"), exist_ok=True)
        for name in ("check.py", "pre-commit", "commit-msg", "pre-push"):
            shutil.copy(os.path.join(TOOLS, name), os.path.join(root, "tools", "retention", name))
        # The reader the check imports, from the plugin's lib folder (#24, #17).
        os.makedirs(os.path.join(root, "plugin", "lib"))
        shutil.copy(os.path.join(TOOLS, "..", "..", "plugin", "lib", "reader.py"), os.path.join(root, "plugin", "lib"))
        shutil.copy(os.path.join(TOOLS, "..", "python"), os.path.join(root, "tools"))
        with open(os.path.join(TOOLS, "split.py"), encoding="utf-8") as f:
            text = f.read()
        with open(os.path.join(root, "tools", "retention", "split.py"), "w", encoding="utf-8") as f:
            f.write(text + f"\nSOURCES.clear()\nSOURCES.update({json.dumps(dict(split.SOURCES))})\n")
        hooks = os.path.join(root, ".githooks")
        os.makedirs(hooks)
        for name, body in (("pre-commit", "#!/bin/sh\nsh tools/retention/pre-commit\n"),
                           ("commit-msg", '#!/bin/sh\nsh tools/retention/commit-msg "$1"\n'),
                           ("pre-push", HOOK_PUSH)):
            with open(os.path.join(hooks, name), "w", encoding="utf-8") as f:
                f.write(body)
            os.chmod(os.path.join(hooks, name), 0o755)
        with open(os.path.join(root, ".git", "info", "exclude"), "a", encoding="utf-8") as f:
            f.write("/.githooks/\n/tools/python\n/tools/retention/*.py\n/tools/retention/pre-*\n/tools/retention/commit-msg\n"
                    "/plugin/bin/\n")
        self.remote = os.path.join(self.repos.tmp.name, "remote.git")
        git(self.repos.tmp.name, "init", "-q", "--bare", self.remote)
        self.run_git("remote", "add", "origin", self.remote)
        self.repos.set("aa.rule.1.1.s1", outcome="kept", target="rule.drybench")
        self.repos.stage(".")
        self.assertEqual(self.run_git("commit", "-q", "-m", "start").returncode, 0)

    def run_git(self, *args, env=None):
        cmd = ["git", "-C", self.repos.root, *GIT[:4], "-c", "core.hooksPath=.githooks", *args]
        return subprocess.run(cmd, capture_output=True, text=True, timeout=120, env=env or split.clean_env())

    def refused(self, r, words):
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(words, r.stdout + r.stderr)

    def test_an_ordinary_commit_and_push_go_through(self):
        self.put("notes.md", "clean\n")
        r = self.run_git("commit", "-q", "-m", "notes")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = self.run_git("push", "-q", "origin", "HEAD:refs/heads/rc")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_commit_that_loses_a_kept_piece(self):
        self.put("plugin/core/WORKFLOW.md", CORE.replace("The lid is opened on a dry bench.", "The lid is opened."))
        self.refused(self.run_git("commit", "-q", "-m", "lose"), "does not hold its text")

    def test_a_verbose_commit_that_removes_a_leak(self):
        self.put("notes.md", "keep the bench dry\n")
        self.assertEqual(self.run_git("commit", "-q", "--no-verify", "-m", "leak").returncode, 0)
        self.put("notes.md", "clean\n")
        r = self.run_git("commit", "-q", "-v", "-e", "-m", "remove the leak", env=dict(split.clean_env(), GIT_EDITOR="true"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_message_holding_an_owner_quote(self):
        self.put("notes.md", "clean\n")
        self.refused(self.run_git("commit", "-q", "-m", "notes\n\nkeep the bench dry"), "found in the commit message")

    def test_a_temporary_index_is_checked_as_its_own(self):
        index = os.path.join(self.repos.tmp.name, "index")
        env = dict(split.clean_env(), GIT_INDEX_FILE=index)
        broken = CORE.replace("The lid is opened on a dry bench.", "The lid is opened.")
        self.assertEqual(self.run_git("read-tree", "HEAD", env=env).returncode, 0)
        self.repos.write("plugin/core/WORKFLOW.md", broken)
        self.assertEqual(self.run_git("add", "plugin/core/WORKFLOW.md", env=env).returncode, 0)
        self.repos.write("plugin/core/WORKFLOW.md", CORE)
        self.refused(self.run_git("commit", "-q", "-m", "tmp", env=env), "does not hold its text")
        self.put("plugin/core/WORKFLOW.md", broken)
        self.assertEqual(self.run_git("read-tree", "HEAD", env=env).returncode, 0)
        self.repos.write("notes.md", "clean\n")
        self.assertEqual(self.run_git("add", "notes.md", env=env).returncode, 0)
        r = self.run_git("commit", "-q", "-m", "tmp", env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_commit_of_paths_is_checked_as_its_own_index(self):
        broken = CORE.replace("The lid is opened on a dry bench.", "The lid is opened.")
        self.repos.write("plugin/core/WORKFLOW.md", broken)
        self.refused(self.run_git("commit", "-q", "-m", "path", "plugin/core/WORKFLOW.md"), "does not hold its text")
        self.put("plugin/core/WORKFLOW.md", broken)
        self.repos.write("plugin/core/WORKFLOW.md", CORE)
        self.repos.write("notes.md", "clean\n")
        self.run_git("add", "-N", "notes.md")
        r = self.run_git("commit", "-q", "-m", "path", "notes.md")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_push_whose_tip_loses_a_kept_piece(self):
        self.put("plugin/core/WORKFLOW.md", CORE.replace("The lid is opened on a dry bench.", "The lid is opened."))
        self.assertEqual(self.run_git("commit", "-q", "--no-verify", "-m", "lose").returncode, 0)
        self.refused(self.run_git("push", "-q", "origin", "HEAD:refs/heads/rc"), "does not hold its text")

    def test_a_push_with_an_earlier_leak_in_a_file_or_a_message(self):
        self.assertEqual(self.run_git("push", "-q", "origin", "HEAD:refs/heads/rc").returncode, 0)
        for name, message, text in (("file", "leak", LONG_WORDS), ("message", "leak\n\nkeep the bench dry", "x\n")):
            with self.subTest(name):
                self.put("notes.md", text)
                self.assertEqual(self.run_git("commit", "-q", "--no-verify", "-m", message).returncode, 0)
                self.put("notes.md", "clean\n")
                self.assertEqual(self.run_git("commit", "-q", "-m", "clean").returncode, 0)
                self.refused(self.run_git("push", "-q", "origin", "HEAD:refs/heads/rc"), "found in")
                self.refused(self.run_git("push", "-q", "origin", "HEAD:refs/heads/new"), "found in")
                self.assertEqual(self.run_git("reset", "-q", "--keep", "HEAD~2").returncode, 0)


if __name__ == "__main__":
    unittest.main()
