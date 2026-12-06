"""25c: the guard command's `show` and `write` of Claude Code's two files (#25, part 3)."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, "plugin", "lib"))
import guards  # noqa: E402

COMMAND = os.path.join(ROOT, "plugin", "bin", "reverse-ponytail-guards")
C, L = guards.CLAUDE, guards.CLAUDE_LOCAL
ALL_FILES = (C, L, guards.CODEX, guards.CODEX_LOCAL, guards.GITIGNORE, guards.HOOKS)


def clean_env():
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.join(os.path.realpath(self.tmp.name), "project")
        os.makedirs(os.path.join(self.root, ".reverse-ponytail"))
        subprocess.run(["git", "init", "-q", self.root], check=True, env=clean_env(), timeout=60)
        self.settings({"gates": "ask", "commands": {"git": ["git"], "gh": ["gh"]}})

    def tearDown(self):
        self.tmp.cleanup()

    def settings(self, value):
        self.put(".reverse-ponytail/settings.json", json.dumps(value))

    def put(self, path, text):
        full = os.path.join(self.root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(text)

    def get(self, path):
        with open(os.path.join(self.root, path), encoding="utf-8") as f:
            return f.read()

    def run_command(self, *args):
        return subprocess.run([sys.executable, COMMAND, *args], cwd=self.root, capture_output=True, text=True,
                              timeout=60, env=clean_env())

    def test_show_writes_nothing_and_write_makes_each_file_check_clean(self):
        r = self.run_command("show")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"== {C}: a new file", r.stdout)
        self.assertIn("+ permissions.deny: Bash(git stash*)", r.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.root, ".claude")))
        for path in ALL_FILES:
            r = self.run_command("write", path)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(guards.check(self.root), [])
        self.assertTrue(self.get(C).endswith("}\n"))
        r = self.run_command("show")
        self.assertEqual(r.stdout.splitlines(), [f"== {p}: unchanged" for p in ALL_FILES])
        self.assertEqual(self.run_command("write", C).stdout.strip(), f"{C}: unchanged")

    def test_the_users_keys_and_rules_are_kept(self):
        mine = {"env": {"A": "1"}, "permissions": {"allow": ["Bash(npm test)"], "ask": ["Bash(npm publish *)"],
                                                   "deny": ["Read(./.env)"], "defaultMode": "default"},
                "hooks": {}}
        self.put(C, json.dumps(mine, indent=4))
        r = self.run_command("show")
        self.assertIn(f"== {C}: ", r.stdout)
        self.assertIn("written back with two-space indents", r.stdout)
        self.run_command("write", C)
        new = json.loads(self.get(C))
        self.assertEqual(new["env"], {"A": "1"})
        self.assertEqual(new["hooks"], {})
        self.assertEqual(new["permissions"]["allow"], ["Bash(npm test)"])
        self.assertEqual(new["permissions"]["defaultMode"], "default")
        self.assertEqual(new["permissions"]["ask"][0], "Bash(npm publish *)")
        self.assertEqual(new["permissions"]["deny"][0], "Read(./.env)")

    def test_after_rule_only_our_ask_rules_are_shown_then_removed_and_the_users_stay(self):
        for path in (C, L):
            self.run_command("write", path)
        value = json.loads(self.get(C))
        value["permissions"]["ask"] += ["Bash(npm publish *)", "Bash(docker push *)"]
        self.put(C, json.dumps(value, indent=2) + "\n")
        self.settings({"gates": "rule-only", "commands": {"git": ["git"], "gh": ["gh"]}})
        r = self.run_command("show")
        self.assertIn("- permissions.ask: Bash(git commit *)", r.stdout)
        self.assertNotIn("npm", r.stdout)
        self.assertNotIn("docker", r.stdout)
        self.assertEqual(json.loads(self.get(C))["permissions"]["ask"][-1], "Bash(docker push *)")
        for path in ALL_FILES:
            self.run_command("write", path)
        self.assertEqual(json.loads(self.get(C))["permissions"]["ask"], ["Bash(npm publish *)", "Bash(docker push *)"])
        self.assertEqual(json.loads(self.get(L))["permissions"]["ask"], [])
        self.assertEqual(guards.check(self.root), [])

    def test_no_empty_list_is_added_to_a_users_file(self):
        self.settings({"gates": "rule-only"})
        self.put(C, json.dumps({"env": {"A": "1"}}))
        self.run_command("write", C)
        new = json.loads(self.get(C))
        self.assertEqual(sorted(new["permissions"]), ["deny"])
        self.assertEqual(new["env"], {"A": "1"})

    def test_a_named_spellings_ask_rules_go_after_rule_only(self):
        self.put(".reverse-ponytail/settings.local.json", json.dumps({"commands": {"git": ["/opt/y/git2"]}}))
        for path in ALL_FILES:
            self.run_command("write", path)
        self.settings({"gates": "rule-only", "commands": {"git": ["git"], "gh": ["gh"]}})
        self.assertIn("- permissions.ask: Bash(git2 commit *)", self.run_command("show").stdout)
        self.run_command("write", L)
        self.assertNotIn("Bash(git2 commit *)", self.get(L))
        self.assertIn("Bash(git2 stash*)", self.get(L))

    def test_a_local_spelling_goes_in_the_local_file_only(self):
        self.put(".reverse-ponytail/settings.local.json", json.dumps({"commands": {"gh": ["/opt/win/GitHub CLI/gh.exe"]}}))
        for path in (C, L):
            self.run_command("write", path)
        self.assertNotIn("gh.exe", self.get(C))
        self.assertIn("Bash(gh.exe issue comment *)", json.loads(self.get(L))["permissions"]["ask"])
        self.assertIn("Bash(gh issue comment *)", json.loads(self.get(L))["permissions"]["ask"])

    def test_a_broken_file_is_named_and_left_alone(self):
        self.put(C, "{not json")
        r = self.run_command("write", C)
        self.assertEqual(r.returncode, 1)
        self.assertIn("not valid JSON", r.stdout)
        self.assertEqual(self.get(C), "{not json")
        self.put(C, json.dumps({"permissions": {"ask": "Bash(x)"}}))
        r = self.run_command("write", C)
        self.assertEqual(r.returncode, 1)
        self.assertIn("permissions.ask is not a list", r.stdout)
        r = self.run_command("show")
        self.assertEqual(r.returncode, 1)

    def test_only_the_guard_files_are_written(self):
        r = self.run_command("write", ".reverse-ponytail/settings.json")
        self.assertEqual(r.returncode, 1)
        self.assertIn("not a file the guard command writes", r.stdout)
        self.assertEqual(self.run_command("write").returncode, 2)


if __name__ == "__main__":
    unittest.main()
