"""25d: Codex's two rules files and the .gitignore lines the guard command writes (#25, parts 2 and 3)."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, "plugin", "lib"))
import guards  # noqa: E402

WIN_GH = "/opt/win/GitHub CLI/gh.exe"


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

    def settings(self, value, local=None):
        self.put(".reverse-ponytail/settings.json", json.dumps(value))
        if local is not None:
            self.put(".reverse-ponytail/settings.local.json", json.dumps(local))

    def put(self, path, text):
        full = os.path.join(self.root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(text)

    def get(self, path):
        with open(os.path.join(self.root, path), encoding="utf-8") as f:
            return f.read()

    def write_all(self):
        for path in (guards.CLAUDE, guards.CLAUDE_LOCAL, guards.CODEX, guards.CODEX_LOCAL, guards.GITIGNORE, guards.HOOKS):
            message, ok = guards.write(self.root, path)
            self.assertTrue(ok, message)


class Text(Case):
    def test_the_committed_file_holds_the_plain_spellings_and_names_no_version(self):
        self.settings({"gates": "ask"}, {"commands": {"gh": [WIN_GH]}})
        self.write_all()
        text = self.get(guards.CODEX)
        self.assertTrue(text.startswith(guards.CODEX_HEAD))
        self.assertNotRegex(text, r"0\.1\.0|dev\.\d")
        self.assertIn('pattern = ["git", "commit"]', text)
        self.assertIn('pattern = ["gh", "issue", ["create", "comment"', text)
        self.assertIn('pattern = ["pkill", "-f"]', text)
        self.assertNotIn("gh.exe", text)
        local = self.get(guards.CODEX_LOCAL)
        self.assertIn(f'pattern = ["{WIN_GH}", "issue"', local)
        self.assertIn(f"match = [\"'{WIN_GH}' issue create x\"]", local)
        self.assertIn(f"not_match = [\"'{WIN_GH}' issue view\"]", local)
        self.assertNotIn('"git"', local)
        self.assertNotIn("pkill", local)
        self.assertEqual(guards.check(self.root), [])

    def test_a_gate_in_the_local_file_does_not_change_the_committed_file(self):
        self.settings({"gates": "ask"}, {"gates": "rule-only"})
        self.write_all()
        self.assertIn('decision = "prompt"', self.get(guards.CODEX))

    def test_rule_only_writes_no_prompt_line(self):
        self.settings({"gates": "rule-only"})
        self.write_all()
        text = self.get(guards.CODEX)
        self.assertNotIn('decision = "prompt"', text)
        self.assertIn('pattern = ["git", "add", ["-A", "--all", "."]]', text)

    def test_plain_git_and_gh_are_guarded_when_settings_json_names_no_commands(self):
        self.settings({"gates": "ask"}, {"commands": {"gh": [WIN_GH]}})
        self.write_all()
        local = json.loads(self.get(guards.CLAUDE_LOCAL))["permissions"]["ask"]
        self.assertIn("Bash(gh issue comment *)", local)
        self.assertIn("Bash(gh.exe issue comment *)", local)

    def test_with_no_local_spelling_there_is_no_local_file(self):
        self.write_all()
        self.assertFalse(os.path.exists(os.path.join(self.root, guards.CODEX_LOCAL)))
        self.assertEqual(guards.check(self.root), [])

    def test_a_dropped_local_spelling_leaves_only_the_header(self):
        self.settings({"gates": "ask"}, {"commands": {"gh": [WIN_GH]}})
        self.write_all()
        self.settings({"gates": "ask"}, {})
        self.assertIn(f"{guards.CODEX_LOCAL}: differs from what the settings call for: setup writes it again",
                      guards.check(self.root))
        lines, _ = guards.show(self.root)
        self.assertIn(f'- pattern = ["{WIN_GH}", "api"],', lines)
        self.write_all()
        self.assertEqual(self.get(guards.CODEX_LOCAL), guards.CODEX_HEAD)
        self.assertNotIn("gh.exe", self.get(guards.CLAUDE_LOCAL))
        self.assertEqual(guards.check(self.root), [])

    def test_a_rules_file_setup_did_not_write_is_left_alone(self):
        self.put(guards.CODEX, 'prefix_rule(pattern = ["rm"], decision = "forbidden")\n')
        message, ok = guards.write(self.root, guards.CODEX)
        self.assertFalse(ok)
        self.assertIn("not written by setup", message)
        self.assertIn(f"{guards.CODEX}: not written by setup; left as it is", guards.check(self.root))


class Ignore(Case):
    def test_check_names_a_local_file_git_would_not_ignore(self):
        for path in (guards.CLAUDE, guards.CLAUDE_LOCAL, guards.CODEX, guards.CODEX_LOCAL, guards.HOOKS):
            guards.write(self.root, path)
        self.assertEqual(guards.check(self.root), [f"{guards.GITIGNORE}: does not ignore {p}" for p in guards.IGNORED])

    def test_a_new_gitignore_gets_both_lines(self):
        self.assertEqual(guards.write(self.root, guards.GITIGNORE)[1], True)
        self.assertEqual(self.get(guards.GITIGNORE), "".join(p + "\n" for p in guards.IGNORED))

    def test_the_users_own_excludes_do_not_count(self):
        excludes = os.path.join(self.root, "..", "excludes")
        with open(excludes, "w") as f:
            f.write(".claude/settings.local.json\n")
        subprocess.run(["git", "-C", self.root, "config", "core.excludesFile", excludes], check=True, timeout=60,
                       env=clean_env())
        with open(os.path.join(self.root, ".git", "info", "exclude"), "a") as f:
            f.write(guards.CODEX_LOCAL + "\n")
        guards.write(self.root, guards.GITIGNORE)
        self.assertEqual(self.get(guards.GITIGNORE), "".join(p + "\n" for p in guards.IGNORED))

    def test_a_tracked_local_file_still_counts_as_ignored(self):
        self.write_all()
        subprocess.run(["git", "-C", self.root, "add", "-f", guards.CLAUDE_LOCAL], check=True, timeout=60,
                       env=clean_env())
        self.assertEqual([f for f in guards.check(self.root) if f.startswith(guards.GITIGNORE)], [])

    def test_crlf_line_endings_are_kept(self):
        with open(os.path.join(self.root, guards.GITIGNORE), "w", newline="") as f:
            f.write("node_modules\r\nbuild")
        guards.write(self.root, guards.GITIGNORE)
        with open(os.path.join(self.root, guards.GITIGNORE), newline="") as f:
            self.assertEqual(f.read(), "node_modules\r\nbuild\r\n" + "".join(p + "\r\n" for p in guards.IGNORED))

    def test_a_gitignore_that_is_not_utf8_is_named_and_the_rest_goes_on(self):
        with open(os.path.join(self.root, guards.GITIGNORE), "wb") as f:
            f.write(b"caf\xe9\n")
        message, ok = guards.write(self.root, guards.GITIGNORE)
        self.assertFalse(ok)
        self.assertIn("could not be read", message)
        self.assertTrue(guards.write(self.root, guards.CLAUDE)[1])
        lines, bad = guards.show(self.root)
        self.assertTrue(bad)
        self.assertIn(f"== {guards.CODEX}: a new file", lines)

    def test_lines_already_ignored_are_not_added_and_a_last_line_is_ended(self):
        self.put(guards.GITIGNORE, "node_modules\n.claude/")
        guards.write(self.root, guards.GITIGNORE)
        self.assertEqual(self.get(guards.GITIGNORE), "node_modules\n.claude/\n" + guards.CODEX_LOCAL + "\n")
        self.assertEqual(guards.write(self.root, guards.GITIGNORE)[0], f"{guards.GITIGNORE}: unchanged")


@unittest.skipUnless(shutil.which("codex"), "codex is not on the path: Codex's own checker not run")
class CodexChecker(Case):
    """The generated files read by `codex execpolicy check`, each by its absolute path."""

    def decision(self, *command):
        args = ["codex", "execpolicy", "check"]
        for path in (guards.CODEX, guards.CODEX_LOCAL):
            if os.path.exists(os.path.join(self.root, path)):
                args += ["--rules", os.path.join(self.root, path)]
        r = subprocess.run(args + ["--", *command], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout).get("decision")

    def test_each_command_of_part_2_gets_its_decision(self):
        self.settings({"gates": "ask"}, {"commands": {"gh": [WIN_GH]}})
        self.write_all()
        for c in (["git", "commit", "-m", "x"], ["git", "push"], ["gh", "issue", "comment", "1"],
                  ["gh", "pr", "merge", "1"], ["gh", "api", "repos/o/r"], [WIN_GH, "issue", "comment", "1"],
                  ["gh", "workflow", "run", "w"], ["git", "commit", "--allow-empty", "-m", "x"]):
            self.assertEqual(self.decision(*c), "prompt", c)
        for c in (["git", "add", "-A"], ["git", "add", "--all"], ["git", "add", "."], ["git", "commit", "-a"],
                  ["git", "commit", "-am", "x"], ["git", "commit", "--all", "-m", "x"], ["git", "commit", "--no-verify", "-m", "x"],
                  ["git", "commit", "-n", "-m", "x"], ["git", "commit", "-nm", "x"], ["git", "stash", "push"],
                  ["git", "checkout", "--", "f"], ["git", "reset", "--hard"], ["git", "push", "--force"],
                  ["git", "push", "-f"], ["git", "push", "--force-with-lease"], ["git", "push", "--no-verify"],
                  ["pkill", "-f", "x"], ["killall", "x"]):
            self.assertEqual(self.decision(*c), "forbidden", c)
        for c in (["git", "status"], ["git", "log"], ["gh", "issue", "view", "1"], ["git", "add", "src"],
                  ["git", "checkout", "dev"], ["git", "reset", "--keep", "x"], ["pkill", "x"]):
            self.assertIsNone(self.decision(*c), c)

    def test_under_rule_only_nothing_prompts(self):
        self.settings({"gates": "rule-only"})
        self.write_all()
        self.assertIsNone(self.decision("git", "commit", "-m", "x"))
        self.assertIsNone(self.decision("gh", "issue", "comment", "1"))
        self.assertEqual(self.decision("git", "add", "-A"), "forbidden")


if __name__ == "__main__":
    unittest.main()
