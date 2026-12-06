"""29b: the command guard's judgement of forbidden commands and its hook (#29, Parts 2 and 3)."""

import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
PLUGIN = os.path.join(ROOT, "plugin")
LIB = os.path.join(PLUGIN, "lib")
sys.path.insert(0, LIB)
import guard  # noqa: E402
import guards  # noqa: E402

CLAUDE_CODE = "claude-code"
CODEX = "codex"


def clean_env(agent=CLAUDE_CODE):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("GIT_") and k not in ("PLUGIN_ROOT", "CLAUDE_PLUGIN_ROOT", "PYTHONDONTWRITEBYTECODE")}
    env["CLAUDE_PLUGIN_ROOT"] = PLUGIN
    if agent == CODEX:
        env["PLUGIN_ROOT"] = PLUGIN
    return env


def project(settings: "str | None" = '{"gates": "ask"}'):
    """A throwaway repository with reverse-ponytail's settings, and git aliases to read."""
    d = tempfile.mkdtemp(prefix="guard-")
    subprocess.run(["git", "init", "-q", d], check=True, env=clean_env(), timeout=60)
    os.makedirs(os.path.join(d, ".reverse-ponytail"))
    if settings is not None:
        with open(os.path.join(d, ".reverse-ponytail", "settings.json"), "w", encoding="utf-8") as f:
            f.write(settings)
    for name, value in (("zap", "!git stash"), ("ci", "commit"), ("aa", "add -A"), ("st", "status"),
                        ("ship", "!git push origin dev")):
        subprocess.run(["git", "-C", d, "config", f"alias.{name}", value], check=True, env=clean_env(), timeout=60)
    return d


def hook(command, cwd, agent=CLAUDE_CODE, plugin=PLUGIN, raw=None):
    """Run the guard as the agent does: the launcher, the hook's input on stdin."""
    data = raw if raw is not None else json.dumps({"tool_name": "Bash", "tool_input": {"command": command},
                                                   "cwd": cwd})
    return subprocess.run(["sh", os.path.join(plugin, "hooks", "run.sh"), "guard"], input=data, capture_output=True,
                          text=True, timeout=60, env=clean_env(agent))


class Judgement(unittest.TestCase):
    """Guard.check, in process: the reason to refuse, or None."""

    @classmethod
    def setUpClass(cls):
        cls.dir = project()
        cls.guard = guard.Guard(["git"], cls.dir)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def refused(self, *commands):
        for c in commands:
            with self.subTest(c):
                self.assertIsNotNone(self.guard.check(c), c)

    def passed(self, *commands):
        for c in commands:
            with self.subTest(c):
                self.assertIsNone(self.guard.check(c), c)

    def test_a_forbidden_command_in_every_form(self):
        self.refused('bash -c "git stash"', "sh -lc 'git stash'", 'eval "git stash"', "eval git stash",
                     "find . -name x -exec git stash \\;", "git -C . stash", "git -c user.name=x stash",
                     "git --git-dir .git stash", "git commit -m x -n", "for f in a b; do git stash; done",
                     "function f { git stash; }; f", "(git stash)", "echo $(git stash)",
                     'git commit -m "Use `git stash` nowhere"', "bash <<'EOF'\ngit stash\nEOF", "git zap",
                     "git stage -A", "git add -- .", "git add ./", "git add :/", "git aa", 'bash -c "pkill -f foo"',
                     "pkill -f x", "pkill -fe x", "pkill --full x", "killall node",
                     "git commit -m \"$(cat <<'X'\nSee (#17 for the launcher\nX\n)\" && git stash",
                     "timeout 120 bash <<'EOF'\ngit stash\nEOF", "sudo bash <<'EOF'\ngit stash\nEOF",
                     "FOO=1 bash <<'EOF'\ngit stash\nEOF", "bash -c -- 'git stash'", "env -S 'git stash'",
                     "coproc git stash", "cat <<\\EOF\nhi\nEOF\ngit stash", "git -C . 2>&1 stash",
                     "git --attr-source HEAD stash")

    def test_each_wrapper(self):
        for w in ("env", "command", "builtin", "exec", "nohup", "time", "nice", "noglob", "sudo", "doas", "ionice",
                  "setsid", "stdbuf", "watch", "xargs", "chronic", "unbuffer"):
            self.refused(f"{w} git stash")
        self.refused("timeout 120 git stash", "flock /tmp/l git stash", "flock /tmp/l -c 'git stash'",
                     "env FOO=1 git stash", "/usr/bin/env git stash")

    def test_each_forbidden_line(self):
        self.refused("git add -A", "git add --all", "git add .", "git commit -a", "git commit -am x",
                     "git commit --all", "git commit --no-verify -m x", "git commit -nm x", "git commit --no-verif",
                     "git stash list", "git checkout -- f", "git reset --hard", "git reset HEAD --hard",
                     "git reset --har", "git push --force", "git push -f", "git push --force-with-lease",
                     "git push --no-verify", "git push origin main --force", "git push --forc", "git reset --ha",
                     "git add --al", "git commit -S -n -m x", "git commit -mx -n")

    def test_forms_only_claude_codes_deny_list_names(self):
        self.refused("git push origin +main", "git checkout dev -- f")

    def test_git_hooks_pointed_elsewhere(self):
        self.refused("git -c core.hooksPath=/x commit -m x", "git -c CORE.HOOKSPATH=/x status",
                     "git -ccore.hooksPath=/x status", "git --config-env=core.hooksPath=H commit -m x",
                     "git --config-env core.hooksPath=H status",
                     "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.hooksPath GIT_CONFIG_VALUE_0=/x git status",
                     "env GIT_CONFIG_PARAMETERS=\"'core.hooksPath'='/x'\" git status",
                     "export GIT_CONFIG_KEY_0=core.hooksPath", "git config core.hooksPath /tmp/h",
                     "git config set core.hooksPath /tmp/h", "git config --unset core.hooksPath",
                     "git config --unset-all core.hooksPath", "git config unset core.hooksPath",
                     "git config --file .git/config core.hooksPath /x", "git config --type path core.hooksPath /x",
                     "declare -x GIT_CONFIG_KEY_0=core.hooksPath", "typeset -x GIT_CONFIG_KEY_0=core.hooksPath",
                     "readonly GIT_CONFIG_KEY_0=core.hooksPath")

    def test_an_alias_defined_in_the_command(self):
        self.refused("git -c alias.x='!git stash' x", "git -c alias.x=status x", "git -c Alias.x=status x",
                     "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=alias.x GIT_CONFIG_VALUE_0='!git stash' git x")

    def test_everyday_commands(self):
        self.passed("git status", "git log --grep commit", "git log --grep stash", "git commit -mnope",
                    'git commit -m x -m "-n is refused"', 'git commit --message "-n is refused"', "git commit -m 'stash this --force later'",
                    "git commit -m 'GIT_CONFIG_KEY_0=alias.x'", "git commit -m 'GIT_CONFIG_KEY_0=core.hooksPath'",
                    "git config --get core.hooksPath", "git config --get alias.x", "echo 'git stash'",
                    "cat > f.py <<'EOF'\nimport os  # git stash\nEOF", "python3 - <<'EOF'\nprint('git push --force')\nEOF",
                    "for f in $(git ls-files); do wc -l $f; done", "git status 2>&1 | head", "pkill node",
                    "pkill -u me node", "kill 1", "git checkout -", "git checkout dev", 'git checkout ""',
                    "git reset -- f", "git reset HEAD -- f", "git reset --keep", "git restore --staged a",
                    "git add src", "git add -- src", "git add ./src", "git st", "git stash-like-name",
                    "git push origin main", "gh issue view 3", "git commit -uno -m x", "git config get core.hooksPath",
                    "git config --type path --get core.hooksPath")

    def test_gated_commands_pass_this_judgement(self):
        # Gated commands are judged in 29c; here only forbidden ones are refused.
        self.passed("git commit -m x", 'bash -c "git commit -m x"', "git push", "git ci -m x")

    def test_the_limits(self):
        # What the reader does not see passes (issue29.question.3).
        self.passed("echo 'git stash' | bash", "G=git; $G stash", "echo stash | xargs git", "bash x.sh",
                    "bash <<< 'git stash'", "find . -exec true \\; -exec git stash \\;",
                    "echo " + "$(echo " * 10 + "git stash" + ")" * 10)

    def test_every_example_the_lists_carry(self):
        for _, decision, _, yes, no in guards.GIT_LINES:
            if decision == "forbidden":
                self.refused("git " + shlex.join(yes), 'bash -c "git %s"' % shlex.join(yes))
                self.passed("git " + shlex.join(no))
        for _, _, _, yes, no in guards.PROCESS_LINES:
            self.refused(shlex.join(yes))
            self.passed(shlex.join(no))

    def test_a_spelling_the_settings_name(self):
        g = guard.Guard(["git", "/opt/tools/mygit"], self.dir)
        self.assertIsNotNone(g.check("mygit stash"))
        self.assertIsNotNone(g.check("/opt/tools/mygit add -A"))
        self.assertIsNotNone(g.check("git.exe stash"))
        self.assertIsNone(g.check("othergit stash"))

    def test_the_reason_names_the_rule(self):
        self.assertEqual(self.guard.check("bash -c 'git stash'"),
                         "`git stash` is forbidden: set files aside with cp into the work folder (rule.nostash)")
        self.assertEqual(self.guard.check("git commit -am x"),
                         "`git commit -a` is forbidden: stage by path, and never skip git's hooks (rule.stagebypath)")


class Hook(unittest.TestCase):
    """The guard as each agent runs it: the launcher, exit 2 and the reason on stderr to refuse."""

    def setUp(self):
        self.dir = project()

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_refused_in_both_agents(self):
        for agent in (CLAUDE_CODE, CODEX):
            r = hook('bash -c "git stash"', self.dir, agent)
            self.assertEqual(r.returncode, 2, agent)
            self.assertEqual(r.stderr, "reverse-ponytail: refused. `git stash` is forbidden: set files aside with "
                                       "cp into the work folder (rule.nostash)\n")
            self.assertEqual(r.stdout, "")

    def test_passed(self):
        r = hook("git status", self.dir)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))

    def test_from_a_subfolder(self):
        sub = os.path.join(self.dir, "src", "deep")
        os.makedirs(sub)
        self.assertEqual(hook("git stash", sub).returncode, 2)

    def test_under_rule_only_forbidden_ones_are_still_refused(self):
        with open(os.path.join(self.dir, ".reverse-ponytail", "settings.json"), "w", encoding="utf-8") as f:
            f.write('{"gates": "rule-only"}')
        self.assertEqual(hook('bash -c "git stash"', self.dir).returncode, 2)

    def test_settings_that_fail_to_read_still_refuse(self):
        with open(os.path.join(self.dir, ".reverse-ponytail", "settings.json"), "w", encoding="utf-8") as f:
            f.write("{not json")
        r = hook("git stash", self.dir)
        self.assertEqual(r.returncode, 2, r.stderr)

    def test_a_spelling_from_the_settings(self):
        with open(os.path.join(self.dir, ".reverse-ponytail", "settings.local.json"), "w", encoding="utf-8") as f:
            f.write('{"commands": {"git": ["/opt/tools/mygit"]}}')
        self.assertEqual(hook("mygit stash", self.dir).returncode, 2)

    def test_no_settings_file_lets_everything_pass(self):
        d = project(settings=None)
        try:
            self.assertEqual(hook("git stash", d).returncode, 0)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_a_repository_inside_the_project_is_not_the_project(self):
        inner = os.path.join(self.dir, "vendor", "inner")
        os.makedirs(inner)
        subprocess.run(["git", "init", "-q", inner], check=True, env=clean_env(), timeout=60)
        self.assertEqual(hook("git stash", inner).returncode, 0)

    def test_odd_input_passes_with_one_line(self):
        for raw in ("", "not json", "[1, 2]", '{"tool_input": [1]}'):
            r = hook(None, self.dir, raw=raw)
            self.assertEqual(r.returncode, 0, raw)
            self.assertRegex(r.stderr, r"^reverse-ponytail: the command guard failed \(\w+\); the command was not "
                                       r"checked\n$", raw)

    def test_input_with_no_command_passes(self):
        for data in ({"tool_input": {}}, {"tool_input": {"command": 3}}, {}):
            r = hook(None, self.dir, raw=json.dumps(data))
            self.assertEqual((r.returncode, r.stderr), (0, ""), data)

    def test_on_windows_the_guard_steps_aside(self):
        # Python reports Windows, as under Git Bash with a Windows Python: a forbidden command passes.
        code = ("import os, sys; sys.path.insert(0, %r); os.name = 'nt'; import guard; sys.exit(guard.main())" % LIB)
        r = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, timeout=60, env=clean_env(),
                           input=json.dumps({"tool_input": {"command": "git stash"}, "cwd": self.dir}))
        self.assertEqual((r.returncode, r.stderr), (0, ""))

    def test_no_bytecode_cache_in_the_plugin(self):
        copy = tempfile.mkdtemp(prefix="guard-plugin-")
        try:
            shutil.copytree(os.path.join(PLUGIN, "hooks"), os.path.join(copy, "hooks"))
            shutil.copytree(LIB, os.path.join(copy, "lib"), ignore=shutil.ignore_patterns("__pycache__"))
            self.assertEqual(hook("git stash", self.dir, plugin=copy).returncode, 2)
            self.assertFalse(os.path.exists(os.path.join(copy, "lib", "__pycache__")))
        finally:
            shutil.rmtree(copy, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
