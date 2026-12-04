"""25e: git's commit-msg and pre-push hooks the plugin installs (#25, part 4), in throwaway repositories."""

import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
HOOKS = os.path.join(ROOT, "plugin", "git-hooks")


def env():
    e = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    e.update(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t",
             GIT_COMMITTER_EMAIL="t@example.invalid", GIT_CONFIG_NOSYSTEM="1", HOME=os.environ.get("HOME", "/tmp"))
    return e


class Case(unittest.TestCase):
    """A repository with the two hooks installed by hand, and a bare remote beside it."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        top = os.path.realpath(self.tmp.name)
        self.remote = os.path.join(top, "remote.git")
        self.repo = os.path.join(top, "repo")
        self.git("init", "-q", "--bare", self.remote, cwd=top)
        self.git("init", "-q", "-b", "main", self.repo, cwd=top)
        self.git("commit", "-q", "--allow-empty", "-m", "base")
        self.git("remote", "add", "origin", self.remote)
        self.git("push", "-q", "origin", "main")
        self.hooks = os.path.join(self.repo, ".git", "hooks")
        for name in ("commit-msg", "pre-push"):
            self.put_hook(name, open(os.path.join(HOOKS, name)).read())

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args, cwd=None, check=True, inp=None):
        r = subprocess.run(["git", *args], cwd=cwd or self.repo, capture_output=True, text=True, timeout=60,
                           env=env(), input=inp)
        if check and r.returncode:
            raise AssertionError(f"git {' '.join(args)}: {r.stderr}")
        return r

    def put_hook(self, name, text, executable=True):
        path = os.path.join(self.hooks, name)
        with open(path, "w", newline="\n") as f:
            f.write(text)
        os.chmod(path, 0o755 if executable else 0o644)

    def commit(self, message):
        return self.git("commit", "--allow-empty", "-m", message, check=False)


class CommitMsg(Case):
    def test_attribution_lines_are_refused_and_named(self):
        for message in ("x\n\nCo-Authored-By: A <a@example.invalid>", "x\n\nco-authored-by: a", "x\n\nClaude-Session: 1",
                        "x\n\n🤖 Generated with [Claude Code](https://example.invalid)", "x\n\n# Generated with Codex",
                        "x\n\n# Co-Authored-By: a", "x\n\nGenerated with  Claude", "x\n\nGenerated with\tCodex",
                        "x\n# ------------------------ >8 ------------------------\nCo-Authored-By: a"):
            r = self.commit(message)
            self.assertNotEqual(r.returncode, 0, message)
            self.assertIn("commit-msg: refusing an attribution line (rule.noattribution)", r.stderr)
        self.assertEqual(self.git("rev-list", "--count", "HEAD").stdout.strip(), "1")

    def test_ordinary_messages_pass(self):
        for message in ("Add the guards", "Generated with split.py", "Fix the Co-Authored-By check in the hook text"):
            self.assertEqual(self.commit(message).returncode, 0, message)

    def test_reading_stops_at_the_scissors_line(self):
        path = os.path.join(self.repo, "msg")
        with open(path, "w") as f:
            f.write("x\n# ------------------------ >8 ------------------------\n"
                    "# Do not modify or remove the line above.\ndiff\n Co-Authored-By: a\n")
        r = subprocess.run(["sh", os.path.join(self.hooks, "commit-msg"), path], capture_output=True, text=True,
                           timeout=60, env=env(), cwd=self.repo)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_the_hook_it_was_installed_beside_runs_after_it(self):
        self.put_hook("commit-msg.chained", '#!/bin/sh\necho "chained $1" >> "$(dirname "$0")/ran"\ngrep -q NO "$1" && exit 1\nexit 0\n')
        self.assertEqual(self.commit("first").returncode, 0)
        self.assertNotEqual(self.commit("NO to this").returncode, 0)
        ran = open(os.path.join(self.hooks, "ran")).read().splitlines()
        self.assertEqual(len(ran), 2)
        self.assertTrue(all(line.startswith("chained ") for line in ran))

    def test_a_chained_hook_that_is_not_executable_is_not_run(self):
        self.put_hook("commit-msg.chained", '#!/bin/sh\nexit 1\n', executable=False)
        self.assertEqual(self.commit("first").returncode, 0)


class PrePush(Case):
    def push(self, *args):
        return self.git("push", *args, check=False)

    def test_a_fast_forward_passes(self):
        self.commit("next")
        self.assertEqual(self.push("-q", "origin", "main").returncode, 0)

    def test_a_push_that_is_not_a_fast_forward_is_refused(self):
        self.git("commit", "-q", "--amend", "--allow-empty", "-m", "base again")
        r = self.push("--force", "origin", "main")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("not a fast-forward (rule.push)", r.stderr)

    def test_a_remote_commit_this_repository_lacks_is_refused(self):
        here = self.git("rev-parse", "HEAD").stdout.strip()
        line = f"refs/heads/main {here} refs/heads/main {'1' * 40}\n"
        r = subprocess.run(["sh", os.path.join(self.hooks, "pre-push"), "origin", self.remote], input=line,
                           capture_output=True, text=True, timeout=60, env=env(), cwd=self.repo)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("fetch first", r.stderr)

    def test_a_new_branch_and_a_deleted_one_pass(self):
        self.git("switch", "-q", "-c", "side")
        self.commit("on side")
        self.assertEqual(self.push("-q", "origin", "side").returncode, 0)
        self.assertEqual(self.push("-q", "origin", "--delete", "side").returncode, 0)

    def test_a_pushed_commit_with_an_attribution_line_is_refused_whatever_made_it(self):
        self.git("switch", "-q", "-c", "side")
        # Made with --no-verify here to stand for a commit commit-msg never saw, as cherry-pick makes.
        self.git("commit", "-q", "--no-verify", "--allow-empty", "-m", "x\n\nCo-Authored-By: a")
        self.git("switch", "-q", "main")
        self.git("cherry-pick", "--allow-empty", "side")
        r = self.push("origin", "main")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("holds an attribution line (rule.noattribution): Co-Authored-By: a", r.stderr)
        self.assertEqual(self.git("ls-remote", self.remote, "main").stdout.split()[0],
                         self.git("rev-parse", "HEAD~1").stdout.strip())

    def test_a_new_branch_and_a_second_ref_are_read_too(self):
        self.git("commit", "-q", "--no-verify", "--allow-empty", "-m", "old\n\nCo-Authored-By: a")
        self.git("push", "-q", "--no-verify", "origin", "main")
        self.git("switch", "-q", "-c", "clean")
        self.commit("clean work")
        self.assertEqual(self.push("-q", "origin", "clean").returncode, 0)
        self.git("switch", "-q", "-c", "side")
        self.git("commit", "-q", "--no-verify", "--allow-empty", "-m", "x\n\nClaude-Session: 1")
        r = self.push("origin", "side")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("refusing refs/heads/side", r.stderr)
        self.git("switch", "-q", "main")
        self.commit("fine")
        r = self.push("origin", "main", "side")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("refusing refs/heads/side", r.stderr)

    def test_a_stored_scissors_line_does_not_hide_a_line_below_it(self):
        self.git("switch", "-q", "-c", "side")
        self.git("commit", "-q", "--no-verify", "--allow-empty", "-m",
                 "x\n# ------------------------ >8 ------------------------\nCo-Authored-By: a")
        self.assertNotEqual(self.push("origin", "side").returncode, 0)

    def test_the_chained_hook_can_refuse_and_is_not_run_unless_executable(self):
        self.put_hook("pre-push.chained", "#!/bin/sh\nexit 1\n")
        self.commit("next")
        self.assertNotEqual(self.push("-q", "origin", "main").returncode, 0)
        self.put_hook("pre-push.chained", "#!/bin/sh\nexit 1\n", executable=False)
        self.assertEqual(self.push("-q", "origin", "main").returncode, 0)

    def test_the_hook_it_was_installed_beside_gets_the_arguments_and_the_list(self):
        self.put_hook("pre-push.chained", '#!/bin/sh\necho "args $1" > "$(dirname "$0")/ran"\ncat >> "$(dirname "$0")/ran"\n')
        self.commit("next")
        self.assertEqual(self.push("-q", "origin", "main").returncode, 0)
        ran = open(os.path.join(self.hooks, "ran")).read().splitlines()
        self.assertEqual(ran[0], "args origin")
        self.assertTrue(ran[1].startswith("refs/heads/main "))


class Shipped(unittest.TestCase):
    def test_the_hooks_are_executable_in_git_and_start_with_their_marker(self):
        for name in ("commit-msg", "pre-push"):
            mode = subprocess.run(["git", "-C", ROOT, "ls-files", "-s", f"plugin/git-hooks/{name}"], capture_output=True,
                                  text=True, timeout=60).stdout.split(" ")[0]
            self.assertEqual(mode, "100755", name)
            lines = open(os.path.join(HOOKS, name)).read().splitlines()
            self.assertEqual(lines[:2], ["#!/bin/sh", "# reverse-ponytail git hook"])

    @unittest.skipUnless(shutil.which("dash"), "dash is not on the path")
    def test_the_hooks_are_posix_shell(self):
        for name in ("commit-msg", "pre-push"):
            r = subprocess.run(["dash", "-n", os.path.join(HOOKS, name)], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
