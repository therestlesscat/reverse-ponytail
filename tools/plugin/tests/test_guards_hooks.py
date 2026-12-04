"""25f: installing git's hooks beside a project's own, as part 4's flow says (#25)."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, "plugin", "bin"))
import guards  # noqa: E402

COMMAND = os.path.join(ROOT, "plugin", "bin", "reverse-ponytail-guards")
VERSION = guards.plugin_version()


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        top = os.path.realpath(self.tmp.name)
        self.saved = dict(os.environ)
        for k in [k for k in os.environ if k.startswith("GIT_")]:
            del os.environ[k]
        self.global_config = os.path.join(top, "gitconfig")
        open(self.global_config, "w").close()
        os.environ.update(GIT_CONFIG_GLOBAL=self.global_config, GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_NAME="t",
                          GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t",
                          GIT_COMMITTER_EMAIL="t@example.invalid")
        self.root = os.path.join(top, "project")
        os.makedirs(os.path.join(self.root, ".reverse-ponytail"))
        self.git("init", "-q", self.root, cwd=top)
        with open(os.path.join(self.root, ".reverse-ponytail/settings.json"), "w") as f:
            json.dump({"gates": "ask"}, f)
        self.hooks = os.path.join(self.root, ".git", "hooks")

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.saved)
        self.tmp.cleanup()

    def git(self, *args, cwd=None):
        r = subprocess.run(["git", *args], cwd=cwd or self.root, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def put(self, path, text, mode=0o755):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", newline="\n") as f:
            f.write(text)
        os.chmod(path, mode)

    def read(self, path):
        with open(path) as f:
            return f.read()

    def hook_failures(self):
        return [f for f in guards.check(self.root) if f.startswith(guards.HOOKS)]


class Install(Case):
    def test_where_none_is_ours_are_copied_stamped_and_executable(self):
        self.assertEqual(self.hook_failures(), [f"{guards.HOOKS}: {n} is not installed in {self.hooks}"
                                                for n in guards.HOOK_NAMES])
        message, ok = guards.write(self.root, guards.HOOKS)
        self.assertTrue(ok, message)
        for name in guards.HOOK_NAMES:
            path = os.path.join(self.hooks, name)
            self.assertEqual(self.read(path).splitlines()[1], f"{guards.MARK} {VERSION}")
            self.assertTrue(os.access(path, os.X_OK))
        self.assertEqual(self.hook_failures(), [])
        self.assertEqual(guards.write(self.root, guards.HOOKS)[0], f"{guards.HOOKS}: unchanged")

    def test_ours_older_is_replaced_and_ours_newer_is_left(self):
        guards.write(self.root, guards.HOOKS)
        path = os.path.join(self.hooks, "pre-push")
        self.put(path, self.read(path).replace(f"{guards.MARK} {VERSION}", f"{guards.MARK} 0.1.0-dev.1"))
        self.assertIn(f"{guards.HOOKS}: pre-push is an older version of ours: setup replaces it", self.hook_failures())
        guards.write(self.root, guards.HOOKS)
        self.assertIn(f"{guards.MARK} {VERSION}\n", self.read(path))
        self.put(path, self.read(path).replace(f"{guards.MARK} {VERSION}", f"{guards.MARK} 9.0.0"))
        self.assertEqual(guards.write(self.root, guards.HOOKS)[0], f"{guards.HOOKS}: unchanged")
        self.assertIn(f"{guards.MARK} 9.0.0\n", self.read(path))

    def test_the_projects_own_hook_is_moved_aside_and_still_runs(self):
        mine = '#!/bin/sh\necho "mine $1" >> "$(dirname "$0")/ran"\ngrep -q NO "$1" && exit 1\nexit 0\n'
        self.put(os.path.join(self.hooks, "commit-msg"), mine)
        lines, _ = guards.show(self.root)
        self.assertIn("+ commit-msg: the hook there moves to commit-msg.chained, and ours runs it after its own check",
                      lines)
        guards.write(self.root, guards.HOOKS)
        self.assertEqual(self.read(os.path.join(self.hooks, "commit-msg.chained")), mine)
        self.git("commit", "-q", "--allow-empty", "-m", "first")
        r = subprocess.run(["git", "commit", "--allow-empty", "-m", "NO"], cwd=self.root, capture_output=True,
                           text=True, timeout=60)
        self.assertNotEqual(r.returncode, 0)
        r = subprocess.run(["git", "commit", "--allow-empty", "-m", "x\n\nCo-Authored-By: a"], cwd=self.root,
                           capture_output=True, text=True, timeout=60)
        self.assertIn("refusing an attribution line", r.stderr)
        self.assertEqual(len(self.read(os.path.join(self.hooks, "ran")).splitlines()), 2)

    def test_a_chained_hook_already_there_stops_it(self):
        self.put(os.path.join(self.hooks, "pre-push"), "#!/bin/sh\nexit 0\n")
        self.put(os.path.join(self.hooks, "pre-push.chained"), "#!/bin/sh\nexit 0\n")
        message, ok = guards.write(self.root, guards.HOOKS)
        self.assertFalse(ok)
        self.assertIn("pre-push.chained is already there", message)
        self.assertFalse(os.path.exists(os.path.join(self.hooks, "commit-msg")))
        self.assertIn(f"{guards.HOOKS}: pre-push in {self.hooks} is another program's: ours is not installed",
                      self.hook_failures())


    def test_a_release_sorts_after_its_dev_versions(self):
        self.assertLess(guards.version_key("0.1.0-dev.43"), guards.version_key("0.1.0"))
        self.assertLess(guards.version_key("0.1.0-dev.9"), guards.version_key("0.1.0-dev.10"))
        self.assertLess(guards.version_key("0.1.0"), guards.version_key("0.2.0-dev.1"))

    def test_a_link_to_nothing_is_left_alone_and_a_hook_git_cannot_run_is_named(self):
        os.makedirs(self.hooks, exist_ok=True)
        os.symlink(os.path.join(self.root, "nowhere"), os.path.join(self.hooks, "commit-msg"))
        message, ok = guards.write(self.root, guards.HOOKS)
        self.assertFalse(ok)
        self.assertIn("is a link to nothing", message)
        self.assertFalse(os.path.exists(os.path.join(self.root, "nowhere")))
        os.remove(os.path.join(self.hooks, "commit-msg"))
        guards.write(self.root, guards.HOOKS)
        os.chmod(os.path.join(self.hooks, "pre-push"), 0o644)
        self.assertEqual(self.hook_failures(), [f"{guards.HOOKS}: pre-push is not executable, so git does not run it"])

    def test_shared_is_taken_only_by_write_git_hooks(self):
        for args in (["bogus", "git-hooks", "--shared"], ["show", "git-hooks", "--shared"], ["write", "x", "--shared"]):
            r = subprocess.run([sys.executable, COMMAND, *args], cwd=self.root, capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 2, args)


class HooksPath(Case):
    def test_a_project_folder_git_does_not_track_takes_them(self):
        self.git("config", "core.hooksPath", ".myhooks")
        self.assertTrue(guards.write(self.root, guards.HOOKS)[1])
        self.assertTrue(os.path.exists(os.path.join(self.root, ".myhooks", "pre-push")))

    def test_a_tracked_folder_takes_them_only_with_shared(self):
        self.put(os.path.join(self.root, ".githooks", "README"), "hooks\n", 0o644)
        self.git("add", ".githooks/README")
        self.git("config", "core.hooksPath", ".githooks")
        message, ok = guards.write(self.root, guards.HOOKS)
        self.assertFalse(ok)
        self.assertIn("git tracks files in .githooks", message)
        self.assertFalse(os.path.exists(os.path.join(self.root, ".githooks", "pre-push")))
        r = subprocess.run([sys.executable, COMMAND, "write", guards.HOOKS, "--shared"], cwd=self.root,
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(os.path.exists(os.path.join(self.root, ".githooks", "pre-push")))

    def test_without_show_scope_a_machine_wide_folder_is_still_found(self):
        shared = os.path.join(os.path.dirname(self.root), "all-hooks")
        self.git("config", "--global", "core.hooksPath", shared)
        real = guards.git_out
        guards.git_out = lambda root, *args: None if "--show-scope" in args else real(root, *args)
        try:
            folder, why = guards.hooks_folder(self.root)
        finally:
            guards.git_out = real
        self.assertIn("core.hooksPath is set in your global config", why)

    def test_a_folder_set_for_the_whole_machine_takes_them_only_with_shared(self):
        shared = os.path.join(os.path.dirname(self.root), "all-hooks")
        self.git("config", "--global", "core.hooksPath", shared)
        message, ok = guards.write(self.root, guards.HOOKS)
        self.assertFalse(ok)
        self.assertIn("core.hooksPath is set in your global config", message)
        lines, bad = guards.show(self.root)
        self.assertFalse(bad)
        self.assertTrue(any("written only with --shared" in line for line in lines))
        self.assertTrue(guards.write(self.root, guards.HOOKS, shared=True)[1])
        self.assertTrue(os.path.exists(os.path.join(shared, "commit-msg")))


if __name__ == "__main__":
    unittest.main()
