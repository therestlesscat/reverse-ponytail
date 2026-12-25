"""24c: a project's settings, checked against the key table and merged (#24, parts 3 and 4)."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, "plugin", "lib"))
import settings  # noqa: E402

C, L = settings.COMMITTED, settings.LOCAL
ADAPTERS = ("testrun-command", "plandoc-claude-docs", "plandoc-chatgpt-pages")
GOOD = {
    "commands": {"git": ["git"], "gh": ["gh"]},
    "adapters": {
        "testrun": {"name": "command", "command": "tools/test", "timeout": 300},
        "plandoc": {"claude": {"name": "claude-docs"}, "codex": {"name": "chatgpt-pages"}},
    },
}


def clean_env():
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


class Case(unittest.TestCase):
    """A throwaway plugin carrying three adapters, and a project beside it."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        top = os.path.realpath(self.tmp.name)
        self.plugin = os.path.join(top, "plugin")
        for folder, names in (("bin", ("check-settings",)), ("lib", ("settings.py", "check-settings.py")),
                              ("hooks", ("run.sh",))):
            os.makedirs(os.path.join(self.plugin, folder))
            for name in names:
                shutil.copy(os.path.join(ROOT, "plugin", folder, name), os.path.join(self.plugin, folder))
        os.makedirs(os.path.join(self.plugin, "adapters"))
        for name in ADAPTERS:
            with open(os.path.join(self.plugin, "adapters", name + ".md"), "w", encoding="utf-8") as f:
                f.write("An adapter.\n")
        self.root = os.path.join(top, "project")
        os.makedirs(os.path.join(self.root, ".reverse-ponytail"))
        subprocess.run(["git", "init", "-q", self.root], check=True, env=clean_env(), timeout=60)

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, path, value):
        with open(os.path.join(self.root, path), "w", encoding="utf-8") as f:
            f.write(value if isinstance(value, str) else json.dumps(value))

    def check(self):
        return settings.check(self.root, self.plugin)

    def fails(self):
        merged, fails = self.check()
        self.assertIsNone(merged)
        return fails


class Failures(Case):
    def test_a_good_file_passes_and_is_its_own_merged_result(self):
        self.put(C, GOOD)
        self.assertEqual(self.check(), (GOOD, []))

    def test_an_unknown_key(self):
        self.put(C, dict(GOOD, gate="ask"))
        self.assertEqual(self.fails(), [f"{C}: gate is not a key the settings know"])

    def test_a_review_adapter_is_not_a_key_the_settings_know(self):
        self.put(C, dict(GOOD, adapters=dict(GOOD["adapters"], review={"name": "agent-review"})))
        self.assertEqual(self.fails(), [f"{C}: adapters.review is not a key the settings know"])

    def test_an_unknown_key_inside_an_adapter(self):
        bad = json.loads(json.dumps(GOOD))
        bad["adapters"]["testrun"]["tol"] = "/x"
        self.put(C, bad)
        self.assertEqual(self.fails(), [f"{C}: adapters.testrun.tol is not a key the testrun adapter command takes"])

    def test_a_required_key_missing(self):
        bad = json.loads(json.dumps(GOOD))
        del bad["adapters"]["plandoc"]["claude"]["name"]
        del bad["adapters"]["testrun"]["command"]
        del bad["adapters"]["testrun"]["timeout"]
        self.put(C, bad)
        self.assertEqual(sorted(self.fails()), [
            f"{C}: adapters.plandoc.claude.name is missing, in this file and the local one",
            f"{C}: adapters.testrun.command is missing, in this file and the local one",
            f"{C}: adapters.testrun.timeout is missing, in this file and the local one",
        ])

    def test_an_entry_with_values_and_no_name_is_named_once(self):
        bad = json.loads(json.dumps(GOOD))
        del bad["adapters"]["testrun"]["name"]
        self.put(C, bad)
        self.assertEqual(self.fails(), [f"{C}: adapters.testrun.name is missing, in this file and the local one"])

    def test_a_value_of_the_wrong_kind(self):
        bad = json.loads(json.dumps(GOOD))
        bad["commands"]["git"] = "git"
        bad["adapters"]["testrun"]["timeout"] = "300"
        self.put(C, bad)
        self.assertEqual(self.fails(), [
            f'{C}: commands.git is "git", not a list of spellings',
            f'{C}: adapters.testrun.timeout is "300", not a whole number of seconds',
        ])

    def test_more_values_of_the_wrong_kind(self):
        for key, value, what in (("timeout", 0, "0, not a whole number of seconds"),
                                 ("timeout", True, "true, not a whole number of seconds"),
                                 ("timeout", 300.5, "300.5, not a whole number of seconds"),
                                 ("command", "", '"", not a text')):
            bad = json.loads(json.dumps(GOOD))
            bad["adapters"]["testrun"][key] = value
            self.put(C, bad)
            self.assertEqual(self.fails(), [f"{C}: adapters.testrun.{key} is {what}"])
        bad = json.loads(json.dumps(GOOD))
        bad["commands"]["gh"] = ["gh", ""]
        self.put(C, bad)
        self.assertEqual(self.fails(), [f'{C}: commands.gh is ["gh", ""], not a list of spellings'])

    def test_a_name_that_is_not_an_adapters_name(self):
        for name in (5, "../plandoc-claude-docs", "Claude-Docs", ""):
            bad = json.loads(json.dumps(GOOD))
            bad["adapters"]["plandoc"]["claude"]["name"] = name
            self.put(C, bad)
            self.assertEqual(self.fails(), [f"{C}: adapters.plandoc.claude.name is {json.dumps(name)}, not an adapter's name"])

    def test_an_adapter_the_plugin_does_not_carry(self):
        bad = json.loads(json.dumps(GOOD))
        bad["adapters"]["plandoc"]["claude"]["name"] = "other-doc"
        self.put(C, bad)
        self.assertEqual(self.fails(), [
            f'{C}: adapters.plandoc.claude.name is "other-doc": the plugin carries no adapters/plandoc-other-doc.md'])

    def test_a_byte_order_mark_is_read_as_the_loading_hook_reads_it(self):
        self.put(C, "\ufeff" + json.dumps(GOOD))
        self.assertEqual(self.check(), (GOOD, []))

    def test_a_file_that_is_not_json(self):
        self.put(C, '{"commands": {},}')
        fails = self.fails()
        self.assertEqual(len(fails), 1)
        self.assertTrue(fails[0].startswith(f"{C}: not valid JSON: "), fails)

    def test_a_local_file_that_is_not_json_is_named_as_the_local_one(self):
        self.put(C, GOOD)
        self.put(L, "gh.exe")
        self.assertTrue(self.fails()[0].startswith(f"{L}: not valid JSON: "))

    def test_a_broken_committed_file_beside_a_local_one_is_its_only_failure(self):
        self.put(C, '{"commands": {},}')
        self.put(L, {"commands": {"gh": ["gh.exe"]}})
        fails = self.fails()
        self.assertEqual(len(fails), 1, fails)
        self.assertTrue(fails[0].startswith(f"{C}: not valid JSON: "), fails)

    def test_no_committed_file_and_a_broken_local_one(self):
        self.put(L, "gh.exe")
        fails = self.fails()
        self.assertEqual(len(fails), 2, fails)
        self.assertTrue(fails[0].startswith(f"{L}: not valid JSON: "), fails)
        self.assertEqual(fails[1], f"{C}: missing: setup writes it")

    def test_deep_nesting_is_named_not_a_traceback(self):
        self.put(C, "[" * 100000 + "]" * 100000)
        self.assertTrue(self.fails()[0].startswith(f"{C}: not valid JSON: "))

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root reads any file")
    def test_a_file_that_cannot_be_read(self):
        self.put(C, GOOD)
        os.chmod(os.path.join(self.root, C), 0)
        self.assertEqual(self.fails(), [f"{C}: could not be read: Permission denied"])

    def test_a_file_that_is_not_an_object(self):
        self.put(C, "[]")
        self.assertEqual(self.fails(), [f"{C}: the file is [], not an object"])

    def test_no_committed_file(self):
        self.assertEqual(self.fails(), [f"{C}: missing: setup writes it"])

    def test_a_failure_in_the_local_file_names_the_local_file(self):
        self.put(C, GOOD)
        self.put(L, {"adapters": {"plandoc": {"codex": {"name": "nosuch"}}}, "commands": {"gh": "gh.exe"}})
        self.assertEqual(self.fails(), [
            f'{L}: commands.gh is "gh.exe", not a list of spellings',
            f'{L}: adapters.plandoc.codex.name is "nosuch": the plugin carries no adapters/plandoc-nosuch.md',
        ])


class Merge(Case):
    def test_a_local_file_adds_a_spelling_and_sets_the_test_runs_time_limit(self):
        self.put(C, GOOD)
        self.put(L, {"commands": {"git": ["git", "git.exe"]}, "adapters": {"testrun": {"timeout": 600}}})
        merged, fails = self.check()
        self.assertEqual(fails, [])
        self.assertEqual(merged["commands"], {"git": ["git", "git.exe"], "gh": ["gh"]})
        self.assertEqual(merged["adapters"]["testrun"], {"name": "command", "command": "tools/test", "timeout": 600})
        self.assertEqual(merged["adapters"]["plandoc"], GOOD["adapters"]["plandoc"])

    def test_a_local_value_replaces_and_cannot_remove(self):
        self.assertEqual(settings.merge({"a": 1, "b": [1, 2], "c": {"d": 1}}, {"a": 2, "b": [], "c": {}}),
                         {"a": 2, "b": [1, 2], "c": {"d": 1}})

    def test_a_local_lists_own_duplicates_are_dropped(self):
        self.assertEqual(settings.merge(["gh"], ["gh.exe", "gh.exe", "gh"]), ["gh", "gh.exe"])


class Command(Case):
    def run_check(self, cwd):
        return subprocess.run(["sh", os.path.join(self.plugin, "bin", "check-settings")], cwd=cwd,
                              capture_output=True, text=True, timeout=60, env=clean_env())

    def test_it_prints_the_merged_result(self):
        self.put(C, GOOD)
        self.put(L, {"commands": {"gh": ["gh.exe"]}})
        r = self.run_check(os.path.join(self.root, ".reverse-ponytail"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(json.loads(r.stdout)["commands"]["gh"], ["gh", "gh.exe"])
        self.assertIn("settings check: 0 failures", r.stderr)

    def test_a_failure_exits_1_and_prints_no_result(self):
        self.put(C, dict(GOOD, commands={"git": "git"}))
        r = self.run_check(self.root)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual(r.stdout, f'{C}: commands.git is "git", not a list of spellings\n')

    def test_gates_is_no_key_since_34(self):  # #34, T3
        self.put(C, dict(GOOD, gates="ask"))
        r = self.run_check(self.root)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual(r.stdout, f"{C}: gates is not a key the settings know\n")

    def test_an_argument_reaches_the_program_through_its_entry_point(self):
        r = subprocess.run(["sh", os.path.join(self.plugin, "bin", "check-settings"), "--bogus"], cwd=self.root,
                           capture_output=True, text=True, timeout=60, env=clean_env())
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)

    def test_outside_a_git_project_it_exits_2(self):
        r = self.run_check(self.plugin)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("no git project here", r.stderr)

    def test_it_writes_no_cache_into_the_plugin(self):
        self.put(C, GOOD)
        env = {k: v for k, v in clean_env().items() if k not in ("PYTHONDONTWRITEBYTECODE", "PYTHONPYCACHEPREFIX")}
        # The program itself, as the launcher does not start it here, and through its entry point (#17).
        for command in ([sys.executable, os.path.join(self.plugin, "lib", "check-settings.py")],
                        ["sh", os.path.join(self.plugin, "bin", "check-settings")]):
            r = subprocess.run(command, cwd=self.root, capture_output=True, text=True, timeout=60, env=env)
            self.assertEqual(r.returncode, 0, r.stderr)
            for folder in ("bin", "lib"):
                self.assertFalse(os.path.exists(os.path.join(self.plugin, folder, "__pycache__")), folder)



class ThisRepository(unittest.TestCase):
    """24h: reverse-ponytail on its own plugin. The local settings file is this machine's, git-ignored."""

    def test_its_settings_pass_the_check(self):
        merged, fails = settings.check(ROOT, os.path.join(ROOT, "plugin"))
        self.assertEqual(fails, [])
        self.assertEqual(merged["adapters"]["testrun"]["command"], "tools/test")
        self.assertEqual(merged["adapters"]["plandoc"],
                         {"claude": {"name": "claude-docs"}, "codex": {"name": "chatgpt-pages"}})

    def test_claude_md_imports_its_own_core_the_local_workflow_and_the_settings(self):
        with open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8") as f:
            imports = [line[1:].strip() for line in f if line.startswith("@")]
        self.assertEqual(imports, ["plugin/core/LOOP.md", ".reverse-ponytail/WORKFLOW.md", C, L, "AGENTS.md"])
        for path in imports[:3]:
            self.assertTrue(os.path.isfile(os.path.join(ROOT, path)), path)

    def test_the_loop_says_to_read_a_steps_rules_whole(self):  # #94: without it no session reads them
        with open(os.path.join(ROOT, "plugin/core/LOOP.md"), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("**Before you act on anything that belongs to a step, have that step's rules in your context, whole.**", text)
        for words in ("from the heading that holds its name to the next", "Read the section from start to end", "or a compaction came since, read them first", "also when you join a step part way"):
            self.assertIn(words, text)

    def test_agents_md_sends_a_session_to_the_core_the_local_workflow_and_the_settings(self):
        with open(os.path.join(ROOT, "AGENTS.md"), encoding="utf-8") as f:
            named = [re.match(r"\d\. `([^`]+)`", line) for line in f]
        self.assertEqual([m.group(1) for m in named if m], ["plugin/core/LOOP.md", ".reverse-ponytail/WORKFLOW.md", C])

    def test_git_ignores_the_local_settings_file(self):
        r = subprocess.run(["git", "-C", ROOT, "check-ignore", "-q", L], timeout=60, env=clean_env())
        self.assertEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
