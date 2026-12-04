"""25b: the guards' rule list, and the check of Claude Code's two files (#25, parts 2 and 3)."""

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, "plugin", "bin"))
import guards  # noqa: E402

COMMAND = os.path.join(ROOT, "plugin", "bin", "reverse-ponytail-guards")


def clean_env():
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def matches(rule, command):
    """Whether a Claude Code Bash rule `Bash(pattern)` matches `command`, as its documentation and
    #25's runs describe it: a `*` stands for any text, spaces and quotes included; a trailing ` *`
    that is the rule's only wildcard also matches the bare command; the program is compared by its
    base name."""
    m = re.match(r"^(?:Bash|PowerShell)\((.*)\)$", rule, re.S)
    assert m, rule
    pattern = m.group(1)
    q = re.match(r'^"([^"]*)"(?: (.*))?$', command, re.S)
    first, rest = (q.group(1), q.group(2) or "") if q else (command.partition(" ")[0], command.partition(" ")[2])
    command = guards.base(first) + (" " + rest if rest else "")
    rx = "".join(".*" if c == "*" else re.escape(c) for c in pattern)
    if re.fullmatch(rx, command, re.S):
        return True
    return pattern.endswith(" *") and pattern.count("*") == 1 and command == pattern[:-2]


def hit(rules, command):
    return [r for r in rules if r.startswith("Bash(") and matches(r, command)]


ALL = guards.claude_rules(["git"], ["gh"], "ask")


class RuleList(unittest.TestCase):
    """What the rules hold, read against real command lines."""

    def test_the_counts_part_2_names(self):
        self.assertEqual(len(guards.GIT_ASK) + len(guards.GIT_DENY), 32)
        self.assertEqual(len(guards.GH_ASK), 49)
        self.assertEqual(len(ALL["ask"]) + len(ALL["deny"]), 2 * (32 + 49 + 2))
        self.assertEqual(len(guards.claude_rules(["git"], ["gh"], "rule-only")["ask"]), 0)

    def test_each_rule_is_written_for_bash_and_for_powershell(self):
        for kind in ("ask", "deny"):
            bash = [r[len("Bash("):] for r in ALL[kind] if r.startswith("Bash(")]
            ps = [r[len("PowerShell("):] for r in ALL[kind] if r.startswith("PowerShell(")]
            self.assertEqual(bash, ps)

    def test_commits_pushes_and_github_writes_are_asked(self):
        for c in ("git commit -m x", "git commit", "git -C . commit -m x", "git -C . commit",
                  "git -c user.name=x commit -m x", "git push", "git push origin dev:rc", "git -C . push",
                  "gh issue comment 25 --body-file f", "gh issue create --title t", "gh pr merge 3",
                  "gh label create next", "gh api markdown -f text=x", "gh api -X POST repos/o/r/labels",
                  "gh api --method=PATCH repos/o/r", "gh api graphql -F query=@q",
                  "/usr/bin/git commit -m x", '"/opt/win/GitHub CLI/gh.exe" issue comment 1'):
            gits = ["git", "git.exe"] if "git.exe" in c else ["git"]
            rules = guards.claude_rules(gits, ["gh", "gh.exe"], "ask")["ask"]
            self.assertTrue(hit(rules, c), c)

    def test_reads_are_not_asked(self):
        for c in ("git status", "git log --oneline --grep fix", "git commit-tree abc", "git diff",
                  "gh issue view 25", "gh issue list", "gh pr view 3", "gh api repos/o/r/issues",
                  "gh auth status", "gh release list"):
            self.assertEqual(hit(ALL["ask"], c), [], c)

    def test_a_git_command_ending_in_the_word_commit_or_push_is_asked_too(self):
        # `git * commit *` asks for a git command holding the word `commit` after another word,
        # and the bare form `git * commit`, which holds a bare `git -C . commit`, for one whose last
        # word it is: one more prompt each, as an ask rule costs (issue25.question.2). A word that only holds it, such as `commits`, is not asked.
        self.assertEqual(hit(ALL["ask"], "git log --oneline --grep commit"), ["Bash(git * commit)"])
        self.assertEqual(hit(ALL["ask"], "git log --grep commit --oneline"), ["Bash(git * commit *)"])
        self.assertEqual(hit(ALL["ask"], "git log --grep commits --oneline"), [])

    def test_the_forbidden_commands_are_denied(self):
        for c in ("git add -A", "git add --all", "git add .", "git commit -am x", "git commit -a -m x",
                  "git commit --all -m x", "git commit --all",
                  "git stash", "git stash push -- f", "git checkout -- f", "git checkout HEAD -- f",
                  "git reset --hard", "git reset HEAD~1 --hard", "git commit -m x --no-verify",
                  "git push --no-verify", "git commit -n -m x", "git commit -nm x",
                  "git -c core.hooksPath=/dev/null commit -m x", "git -c core.hookspath=x commit -m x",
                  "git push --force", "git push origin main --force", "git push --force-with-lease",
                  "git push -f", "git push origin main -f", "git push origin +main",
                  "git commit -m \"x\n\nCo-Authored-By: a <a@example.invalid>\"",
                  "git commit -m \"x\n\nCo-authored-by: a\"",
                  "git commit -m \"x\n\nClaude-Session: 1\"", "git commit -m \"x\n\nGenerated with [Claude Code](u)\"",
                  "git commit -m \"x\n\nGenerated with Codex\"", "pkill -f node", "killall node"):
            self.assertTrue(hit(ALL["deny"], c), c)

    def test_ordinary_commands_and_messages_are_not_denied(self):
        for c in ("git add .gitignore", "git add src/a.py", "git commit --amend -m x",
                  "git commit -m \"drop the stash fallback\"", "git commit -m \"fix: add -A handling\"",
                  "git commit -m \"parse -n flag\"", "git commit -m \"Generated with split.py\"",
                  "git commit -m \"say core.hooksPath\"", "git config --get core.hooksPath", "git commit --allow-empty -m x",
                  "git push origin dev:rc", "git checkout dev", "git reset --keep HEAD~1", "pkill node"):
            self.assertEqual(hit(ALL["deny"], c), [], c)

    def test_a_spelling_is_written_by_its_base_name(self):
        self.assertEqual(guards.base("/opt/win/GitHub CLI/gh.exe"), "gh.exe")
        self.assertEqual(guards.base(r"C:\Tools\Git\cmd\git.exe"), "git.exe")
        self.assertEqual(guards.base('"/opt/win/GitHub CLI/gh.exe"'), "gh.exe")
        self.assertEqual(guards.commands({"commands": {"gh": ["gh", "/opt/a/gh", "/opt/win/GitHub CLI/gh.exe"]}}, "gh"),
                         ["gh", "gh.exe"])

    def test_missing_keys_read_as_ask_and_plain_git_and_gh(self):
        self.assertEqual(guards.gates({}), "ask")
        self.assertEqual(guards.commands({}, "git"), ["git"])
        self.assertEqual(guards.commands({"commands": {"git": ["git.exe"]}}, "gh"), ["gh"])
        # Plain git and gh are always guarded, a spelling named beside them or not.
        self.assertEqual(guards.commands({"commands": {"git": ["git.exe"]}}, "git"), ["git", "git.exe"])

    def test_own_is_exact_strings_of_ours_only(self):
        # Only git and gh rules are setup's own (issue25.question.13): git's tails after git, git.exe
        # or a git spelling the settings name, gh's after gh, gh.exe or a gh spelling they name.
        for r in ("Bash(git push *)", "PowerShell(git.exe stash*)", "Bash(gh.exe issue comment *)",
                  "Bash(pkill -f*)"):
            self.assertTrue(guards.own(r), r)
        self.assertTrue(guards.own("Bash(mygit commit *)", gits=["mygit"]))
        self.assertTrue(guards.own("Bash(my gh issue comment *)", ghs=["my gh"]))
        for r in ("Bash(docker push *)", "Bash(npm push *)", "Bash(mygit commit *)", "Bash(git issue comment *)",
                  "Bash(gh push *)", "Bash(git push origin *)", "Bash(git commit)", "Read(./x)",
                  "Bash(gh issue view *)", "Bash(git stash *)", "Bash(commit *)", "Bash(pkill -f x*)", 3):
            self.assertFalse(guards.own(r), r)

    def test_a_mistyped_gate_reads_as_ask(self):
        for v in ({}, {"gates": "ask"}, {"gates": "Ask"}, {"gates": "rule_only"}, {"gates": None}, []):
            self.assertEqual(guards.gates(v), "ask", v)
        self.assertEqual(guards.gates({"gates": "rule-only"}), "rule-only")


def claude(fails):
    """The check's lines about Claude Code's two files; Codex's and .gitignore's are 25d's."""
    return [f for f in fails if f.startswith(".claude/") or f.startswith(".reverse-ponytail/")]


class Project(unittest.TestCase):
    """A throwaway project with its settings and Claude Code's two files."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.join(os.path.realpath(self.tmp.name), "project")
        os.makedirs(os.path.join(self.root, ".reverse-ponytail"))
        os.makedirs(os.path.join(self.root, ".claude"))
        subprocess.run(["git", "init", "-q", self.root], check=True, env=clean_env(), timeout=60)
        self.put(".reverse-ponytail/settings.json", {"gates": "ask", "commands": {"git": ["git"], "gh": ["gh"]}})
        self.put(".reverse-ponytail/settings.local.json", {"commands": {"gh": ["/opt/win/GitHub CLI/gh.exe"]}})

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, path, value):
        with open(os.path.join(self.root, path), "w", encoding="utf-8") as f:
            f.write(value if isinstance(value, str) else json.dumps(value))

    def write_expected(self, extra=None):
        committed, merged, fails = guards.read_settings(self.root)
        self.assertEqual(fails, [])
        want = guards.expected(committed, merged)
        for path, rules in want.items():
            value = {"permissions": {k: list(v) for k, v in rules.items()}}
            if extra:
                value = extra(path, value)
            self.put(path, value)
        return want

    def test_the_committed_file_holds_plain_spellings_and_the_local_one_all(self):
        want = self.write_expected()
        self.assertNotIn("Bash(gh.exe issue comment *)", want[guards.CLAUDE]["ask"])
        self.assertIn("Bash(gh issue comment *)", want[guards.CLAUDE]["ask"])
        self.assertIn("Bash(gh issue comment *)", want[guards.CLAUDE_LOCAL]["ask"])
        self.assertIn("Bash(gh.exe issue comment *)", want[guards.CLAUDE_LOCAL]["ask"])
        self.assertEqual(claude(guards.check(self.root)), [])

    def test_a_missing_rule_is_named(self):
        def drop(path, value):
            if path == guards.CLAUDE:
                value["permissions"]["deny"].remove("Bash(git stash*)")
            return value
        self.write_expected(drop)
        self.assertEqual(claude(guards.check(self.root)), [f"{guards.CLAUDE}: permissions.deny lacks Bash(git stash*)"])

    def test_after_rule_only_our_ask_rules_are_left_over_and_the_users_are_not(self):
        def mine(path, value):
            value["permissions"]["ask"].append("Bash(npm publish *)")
            value["env"] = {"A": "1"}
            return value
        self.write_expected(mine)
        self.put(".reverse-ponytail/settings.json", {"gates": "rule-only", "commands": {"git": ["git"], "gh": ["gh"]}})
        fails = claude(guards.check(self.root))
        self.assertTrue(fails)
        self.assertTrue(all("which the settings no longer call for" in f for f in fails))
        self.assertFalse(any("npm" in f for f in fails))
        self.assertIn(f"{guards.CLAUDE}: permissions.ask holds Bash(git commit *), which the settings no longer call for",
                      fails)

    def test_a_gate_in_the_local_file_is_not_read_and_is_named(self):
        self.put(".reverse-ponytail/settings.local.json", {"gates": "rule-only"})
        want = self.write_expected()
        self.assertIn("Bash(git commit *)", want[guards.CLAUDE]["ask"])
        self.assertIn("Bash(git commit *)", want[guards.CLAUDE_LOCAL]["ask"])
        self.assertEqual(claude(guards.check(self.root)),
                         [".reverse-ponytail/settings.local.json: gates is read from "
                          ".reverse-ponytail/settings.json only; this one is not used"])

    def test_a_dropped_spelling_leaves_its_rules_in_place(self):
        # A rule naming a program the settings no longer name is not setup's to remove
        # (issue25.question.13): it stays, and check says nothing of it.
        self.put(".reverse-ponytail/settings.local.json", {"commands": {"git": ["/opt/y/git2"]}})
        self.write_expected()
        self.put(".reverse-ponytail/settings.local.json", {})
        self.assertEqual(claude(guards.check(self.root)), [])

    def test_a_named_spellings_rules_are_ours_to_report(self):
        self.put(".reverse-ponytail/settings.local.json", {"commands": {"git": ["/opt/y/git2"]}})
        self.write_expected()
        self.put(".reverse-ponytail/settings.json", {"gates": "rule-only", "commands": {"git": ["git"], "gh": ["gh"]}})
        self.assertIn(f"{guards.CLAUDE_LOCAL}: permissions.ask holds Bash(git2 commit *), which the settings no "
                      "longer call for", claude(guards.check(self.root)))

    def test_missing_and_broken_files_are_named(self):
        self.assertEqual(claude(guards.check(self.root)), [f"{guards.CLAUDE}: missing: setup writes it",
                                                   f"{guards.CLAUDE_LOCAL}: missing: setup writes it"])
        self.write_expected()
        self.put(guards.CLAUDE, "{not json")
        fails = claude(guards.check(self.root))
        self.assertEqual(len(fails), 1)
        self.assertTrue(fails[0].startswith(f"{guards.CLAUDE}: not valid JSON"))
        os.remove(os.path.join(self.root, ".reverse-ponytail/settings.json"))
        self.assertEqual(claude(guards.check(self.root)), [".reverse-ponytail/settings.json: missing: setup writes it"])

    def test_the_command_checks_the_project_it_runs_in(self):
        self.write_expected()
        for path in (guards.CODEX, guards.CODEX_LOCAL, guards.GITIGNORE, guards.HOOKS):
            guards.write(self.root, path)
        r = subprocess.run([sys.executable, COMMAND, "check"], cwd=os.path.join(self.root, ".claude"),
                           capture_output=True, text=True, timeout=60, env=clean_env())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("guards check: 0 failures", r.stderr)
        r = subprocess.run([sys.executable, COMMAND, "nonsense"], cwd=self.root, capture_output=True, text=True,
                           timeout=60, env=clean_env())
        self.assertEqual(r.returncode, 2)


class Shipped(unittest.TestCase):
    """What an installed plugin gets: the command executable, the plugin's scripts with LF endings."""

    def test_the_command_is_executable_in_git(self):
        mode = subprocess.run(["git", "-C", ROOT, "ls-files", "-s", "plugin/bin/reverse-ponytail-guards"],
                              capture_output=True, text=True, timeout=60).stdout.split(" ")[0]
        self.assertEqual(mode, "100755", "plugin/bin/reverse-ponytail-guards is not executable in git")

    def test_the_plugins_scripts_keep_lf_endings(self):
        for path in ("plugin/bin/reverse-ponytail-guards", "plugin/bin/guards.py", "plugin/git-hooks/commit-msg"):
            out = subprocess.run(["git", "-C", ROOT, "check-attr", "eol", "--", path], capture_output=True,
                                 text=True, timeout=60).stdout.strip()
            self.assertEqual(out, f"{path}: eol: lf")


if __name__ == "__main__":
    unittest.main()
