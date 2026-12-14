"""24a: the plugin's copy of the core is kept equal to the root's core files (#24, part 1)."""

import os
import subprocess
import tempfile
import unittest

import build

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
GIT = ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "core.hooksPath=/dev/null"]


def clean_env():
    """The environment without git's hook variables, so a test run from a hook reads its own repository."""
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


class Repo:
    """A throwaway repository holding a core and the plugin's copy of it."""

    def __init__(self):
        self.dir = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self.dir.name)
        self.git("init", "-q", ".")
        self.write("WORKFLOW.md", "# The core\n\n- A rule.\n")
        self.write("WORKFLOW-BACKGROUND.md", "# Backgrounds\n\n- A case.\n")
        self.write("CHANGES.md", "# Changes\n\n## 0.1.0\n")
        self.write(build.MANIFEST, '{"name": "probe"}\n')
        build.build(self.root)
        self.git("add", "-A")
        self.git("commit", "-qm", "base")

    def git(self, *args):
        r = subprocess.run(["git", "-C", self.root, *GIT, *args], capture_output=True, text=True,
                           timeout=60, env=clean_env())
        if r.returncode:
            raise RuntimeError(r.stderr)
        return r.stdout

    def write(self, path, text):
        full = os.path.join(self.root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8", newline="") as f:
            f.write(text)

    def close(self):
        self.dir.cleanup()


class Copy(unittest.TestCase):
    def setUp(self):
        self.repo = Repo()
        self.env = os.environ.copy()
        os.environ.clear()
        os.environ.update(clean_env())

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.env)
        self.repo.close()

    def check(self, mode="work", sha=None):
        return build.check(self.repo.root, mode, sha)

    def test_a_fresh_build_passes_in_each_mode(self):
        head = self.repo.git("rev-parse", "HEAD").strip()
        self.assertEqual(self.check(), [])
        self.assertEqual(self.check("staged"), [])
        self.assertEqual(self.check("commit", head), [])

    def test_the_root_core_edited_and_the_copy_not_rebuilt(self):
        self.repo.write("WORKFLOW.md", "# The core\n\n- A rule, changed.\n")
        self.assertEqual(self.check(), ["plugin/core/WORKFLOW.md differs from WORKFLOW.md: " + build.HINT])
        build.build(self.repo.root)
        self.assertEqual(self.check(), [])

    def test_a_changelog_edited_and_the_copy_not_rebuilt(self):
        self.repo.write("CHANGES.md", "# Changes\n\n## 0.1.1\n")
        self.assertEqual(self.check(), ["plugin/core/CHANGES.md differs from CHANGES.md: " + build.HINT])

    def test_the_backgrounds_edited_and_the_copy_not_rebuilt(self):
        # #27: the backgrounds live in a file of their own, carried with the rules.
        self.repo.write("WORKFLOW-BACKGROUND.md", "# Backgrounds\n\n- A case, changed.\n")
        self.assertEqual(self.check(), ["plugin/core/WORKFLOW-BACKGROUND.md differs from WORKFLOW-BACKGROUND.md: "
                                        + build.HINT])
        build.build(self.repo.root)
        self.assertEqual(self.check(), [])
        os.remove(os.path.join(self.repo.root, "plugin/core/WORKFLOW-BACKGROUND.md"))
        self.assertEqual(self.check(), ["plugin/core/WORKFLOW-BACKGROUND.md is missing: " + build.HINT])

    def test_staged_reads_the_index_not_the_working_tree(self):
        self.repo.write("WORKFLOW.md", "# The core\n\n- Staged.\n")
        self.repo.git("add", "WORKFLOW.md")
        self.assertEqual(self.check("staged"), ["plugin/core/WORKFLOW.md differs from WORKFLOW.md: " + build.HINT])
        build.build(self.repo.root)
        self.assertEqual(self.check("staged"), ["plugin/core/WORKFLOW.md differs from WORKFLOW.md: " + build.HINT])
        self.repo.git("add", "plugin/core/WORKFLOW.md")
        self.assertEqual(self.check("staged"), [])
        self.repo.write("plugin/core/WORKFLOW.md", "an unstaged edit\n")
        self.assertEqual(self.check("staged"), [])

    def test_a_commit_whose_copy_is_stale(self):
        self.repo.write("WORKFLOW.md", "# The core\n\n- Committed alone.\n")
        self.repo.git("commit", "-qam", "root only")
        head = self.repo.git("rev-parse", "HEAD").strip()
        self.assertEqual(self.check("commit", head),
                         ["plugin/core/WORKFLOW.md differs from WORKFLOW.md: " + build.HINT])
        self.assertEqual(self.check("commit", head + "^"), [])

    def test_a_missing_copy_and_a_file_the_build_does_not_write(self):
        os.remove(os.path.join(self.repo.root, "plugin/core/CHANGES.md"))
        self.repo.write("plugin/core/notes.md", "extra\n")
        self.assertEqual(self.check(), [
            "plugin/core/CHANGES.md is missing: " + build.HINT,
            "plugin/core/notes.md is not written by the build: plugin/core/ holds only WORKFLOW.md, WORKFLOW-BACKGROUND.md, CHANGES.md",
        ])
        self.repo.git("add", "-A")
        self.assertEqual(len(self.check("staged")), 2)

    def test_a_root_core_file_deleted(self):
        self.repo.git("rm", "-q", "WORKFLOW.md")
        self.assertEqual(self.check("staged"), ["WORKFLOW.md is missing, so plugin/core/WORKFLOW.md cannot be checked"])

    def test_a_commit_is_read_from_its_own_tree_not_the_index(self):
        self.repo.write("plugin/core/notes.md", "extra\n")
        self.repo.git("add", "-A")
        self.repo.git("commit", "-qm", "extra")
        head = self.repo.git("rev-parse", "HEAD").strip()
        self.repo.git("rm", "-q", "--cached", "plugin/core/notes.md")
        self.assertEqual(len(self.check("commit", head)), 1)
        self.assertEqual(self.check("staged"), [])

    def test_a_byte_that_differs_only_in_line_endings(self):
        self.repo.write("plugin/core/WORKFLOW.md", "# The core\r\n\r\n- A rule.\r\n")
        self.assertEqual(self.check(), ["plugin/core/WORKFLOW.md differs from WORKFLOW.md: " + build.HINT])


class Wrappers(unittest.TestCase):
    """The hooks' wrappers, run in a throwaway repository that holds them and the build script."""

    def setUp(self):
        self.repo = Repo()
        for name in ("build.py", "version.py", "pre-commit", "pre-push"):
            with open(os.path.join(ROOT, "tools/plugin", name), encoding="utf-8") as f:
                self.repo.write("tools/plugin/" + name, f.read())
        self.repo.git("add", "-A")
        self.repo.git("commit", "-qm", "tools")

    def tearDown(self):
        self.repo.close()

    def sh(self, *args):
        return subprocess.run(["sh", *args], cwd=self.repo.root, capture_output=True, text=True,
                              timeout=120, env=clean_env())

    def test_pre_commit_reads_what_is_staged(self):
        self.repo.write("WORKFLOW.md", "# The core\n\n- Staged alone.\n")
        self.repo.git("add", "WORKFLOW.md")
        build.build(self.repo.root)
        r = self.sh("tools/plugin/pre-commit")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("plugin/core/WORKFLOW.md differs from WORKFLOW.md", r.stderr)
        self.repo.git("add", "plugin/core/WORKFLOW.md")
        self.assertEqual(self.sh("tools/plugin/pre-commit").returncode, 0)

    def test_pre_commit_reads_the_temporary_index_of_a_commit_of_paths(self):
        hooks = os.path.join(self.repo.root, ".git", "test-hooks")
        os.makedirs(hooks)
        with open(os.path.join(hooks, "pre-commit"), "w", encoding="utf-8") as f:
            f.write("#!/bin/sh\nsh tools/plugin/pre-commit\n")
        os.chmod(os.path.join(hooks, "pre-commit"), 0o755)
        self.repo.write("WORKFLOW.md", "# The core\n\n- Committed without its copy.\n")
        build.build(self.repo.root)
        self.repo.git("add", "WORKFLOW.md", "plugin/core/WORKFLOW.md")
        r = subprocess.run(["git", "-C", self.repo.root, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                            "-c", f"core.hooksPath={hooks}", "commit", "-qm", "root only", "WORKFLOW.md"],
                           capture_output=True, text=True, timeout=120, env=clean_env())
        self.assertNotEqual(r.returncode, 0, "a commit of WORKFLOW.md alone went in with a stale copy")
        self.assertIn("plugin/core/WORKFLOW.md differs from WORKFLOW.md", r.stderr)

    def test_commit_alone_reads_that_commit(self):
        self.repo.write("WORKFLOW.md", "# The core\n\n- Committed alone.\n")
        self.repo.git("commit", "-qam", "root only")
        build.build(self.repo.root)
        self.repo.git("add", "plugin/core/WORKFLOW.md")
        script = os.path.join(self.repo.root, "tools/plugin/build.py")
        r = subprocess.run(["python3", "-B", script, "--commit", "HEAD"], capture_output=True, text=True,
                           timeout=60, env=clean_env())
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("plugin/core/WORKFLOW.md differs from WORKFLOW.md", r.stderr)

    def test_pre_push_reads_each_pushed_commit(self):
        base = self.repo.git("rev-parse", "HEAD").strip()
        self.repo.write("WORKFLOW.md", "# The core\n\n- Committed alone.\n")
        self.repo.git("commit", "-qam", "root only")
        stale = self.repo.git("rev-parse", "HEAD").strip()
        build.build(self.repo.root)
        self.repo.git("commit", "-qam", "copy rebuilt")
        tip = self.repo.git("rev-parse", "HEAD").strip()
        r = self.sh("tools/plugin/pre-push", tip, base)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn(f"commit {stale[:12]}: plugin/core/WORKFLOW.md differs from WORKFLOW.md", r.stderr)
        self.assertEqual(self.sh("tools/plugin/pre-push", tip, stale).returncode, 0)

    def test_pre_push_of_a_new_branch_skips_commits_made_before_the_plugin(self):
        self.repo.git("checkout", "-q", "--orphan", "early")
        self.repo.git("rm", "-rq", "--cached", "plugin")
        self.repo.git("commit", "-qm", "before the plugin")
        early = self.repo.git("rev-parse", "HEAD").strip()
        self.repo.git("add", "plugin")
        self.repo.git("commit", "-qm", "the plugin")
        tip = self.repo.git("rev-parse", "HEAD").strip()
        self.assertEqual(build.tracked(self.repo.root, "commit", early) & {build.MANIFEST}, set())
        self.assertEqual(self.sh("tools/plugin/pre-push", tip, build.ZERO).returncode, 0)


class ThisRepository(unittest.TestCase):
    def test_this_repositorys_copy_is_current(self):
        r = subprocess.run(["python3", "-B", os.path.join(ROOT, "tools/plugin/build.py"), "--check"],
                           capture_output=True, text=True, timeout=60, env=clean_env())
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_commit_that_does_not_exist(self):
        r = subprocess.run(["python3", "-B", os.path.join(ROOT, "tools/plugin/build.py"), "--commit", "nosuchref"],
                           capture_output=True, text=True, timeout=60, env=clean_env())
        self.assertEqual(r.returncode, 2, r.stderr)


if __name__ == "__main__":
    unittest.main()
