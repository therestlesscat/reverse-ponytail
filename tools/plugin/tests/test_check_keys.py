"""24d: the key check on a project, its local workflow against its copy of the core (#24, part 4)."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
GIT = ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "core.hooksPath=/dev/null"]
LOCAL, CORE, CHANGES = ".reverse-ponytail/WORKFLOW.md", ".reverse-ponytail/core/WORKFLOW.md", ".reverse-ponytail/core/CHANGES.md"
BACKGROUNDS = ".reverse-ponytail/core/WORKFLOW-BACKGROUND.md"
BACKGROUNDS_TEXT = "# Backgrounds\n\n<a id=\"background.start\"></a>\n\n## 1. Start\n\n- **[rule.keys](WORKFLOW.md#rule.keys): named.** A case.\n"

LOCAL_TEXT = """# Local workflow: a project

- <a id="localrule.1.mat"></a>**localrule.1.mat:** Adds to [rule.keys](core/WORKFLOW.md#rule.keys).
- A typo: [rule.kyes](core/WORKFLOW.md#rule.kyes).
"""
CORE_TEXT = "# The loop\n\n- <a id=\"rule.keys\"></a>**rule.keys:** Every rule has a key.\n"
CHANGES_TEXT = "# Changes\n\n## 0.1.0\n\n- [rule.keys](WORKFLOW.md#rule.keys) is new.\n"
# The project's own files and an adapter, each defining a key the local workflow may name.
OWN = {
    "CHANGES.md": "- <a id=\"rule.own\"></a>**rule.own:** The project's own.\n",
    "docs/notes.md": "- <a id=\"rule.notes\"></a>**rule.notes:** Notes.\n",
    ".reverse-ponytail/core/adapters/testrun-command.md": "- <a id=\"rule.adapter\"></a>**rule.adapter:** An adapter.\n",
}


def clean_env():
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")
            and k not in ("PYTHONDONTWRITEBYTECODE", "PYTHONPYCACHEPREFIX")}


class Case(unittest.TestCase):
    """A throwaway plugin's bin folder, and a project beside it holding the three files."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        top = os.path.realpath(self.tmp.name)
        self.bin = os.path.join(top, "plugin", "bin")
        for folder, names in (("bin", ("check-keys",)), ("lib", ("keycheck.py", "reader.py", "check-keys.py")),
                              ("hooks", ("run.sh",))):
            os.makedirs(os.path.join(top, "plugin", folder))
            for name in names:
                shutil.copy(os.path.join(ROOT, "plugin", folder, name), os.path.join(top, "plugin", folder))
        self.root = os.path.join(top, "project")
        os.makedirs(self.root)
        self.git("init", "-q", ".")
        for path, text in ((LOCAL, LOCAL_TEXT), (CORE, CORE_TEXT), (BACKGROUNDS, BACKGROUNDS_TEXT), (CHANGES, CHANGES_TEXT),
                           *OWN.items()):
            self.put(path, text)

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        subprocess.run(["git", "-C", self.root, *GIT, *args], check=True, capture_output=True, timeout=60,
                       env=clean_env())

    def put(self, path, text):
        full = os.path.join(self.root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(text)

    def run_check(self, cwd=None):
        return subprocess.run(["sh", os.path.join(self.bin, "check-keys")], cwd=cwd or self.root,
                              capture_output=True, text=True, timeout=60, env=clean_env())


class Project(Case):
    def test_the_good_link_passes_and_the_typo_is_named_untracked(self):
        r = self.run_check()
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual(r.stdout, f"{LOCAL}:4: rule.kyes is not defined in core/WORKFLOW.md\n")
        self.assertIn("key check: 4 files, 3 keys, 1 failures", r.stderr)

    def test_the_projects_own_files_and_adapters_define_no_key(self):
        self.put(LOCAL, LOCAL_TEXT.replace("- A typo: [rule.kyes](core/WORKFLOW.md#rule.kyes).\n",
                                           "- `rule.own`, `rule.notes` and `rule.adapter`.\n"))
        r = self.run_check()
        self.assertEqual(r.stdout.splitlines(), [f"{LOCAL}:4: rule.{k} is not defined in anywhere" for k in ("adapter", "notes", "own")])

    def test_it_passes_once_the_typo_is_fixed_from_a_subfolder(self):
        self.put(LOCAL, LOCAL_TEXT.replace("kyes", "keys"))
        r = self.run_check(os.path.join(self.root, "docs"))
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)

    def test_a_local_rule_defined_at_head_and_deleted_passes(self):
        # #39: a local rule may be deleted, its key with it.
        self.put(LOCAL, LOCAL_TEXT.replace("kyes", "keys"))
        self.git("add", "-A")
        self.git("commit", "-qm", "setup")
        self.put(LOCAL, LOCAL_TEXT.replace("kyes", "keys").replace(
            '- <a id="localrule.1.mat"></a>**localrule.1.mat:** Adds', "- Adds"))
        r = self.run_check()
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)

    def test_a_byte_that_is_not_utf_8_is_read(self):
        with open(os.path.join(self.root, LOCAL), "wb") as f:
            f.write(LOCAL_TEXT.replace("A typo", "A typ\xe9").encode("latin-1"))
        r = self.run_check()
        self.assertEqual(r.stdout, f"{LOCAL}:4: rule.kyes is not defined in core/WORKFLOW.md\n", r.stderr)

    def test_a_missing_copy_is_named(self):
        os.remove(os.path.join(self.root, CORE))
        r = self.run_check()
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stdout.splitlines()[0], f"{CORE}: missing: setup writes it")
        self.assertIn(f"{LOCAL}:3: rule.keys is not defined in core/WORKFLOW.md", r.stdout.splitlines())

    def test_a_key_the_local_workflow_defines_again_is_named_there(self):
        self.put(LOCAL, LOCAL_TEXT.replace("kyes", "keys") + "- <a id=\"rule.keys\"></a>**rule.keys:** Again.\n")
        r = self.run_check()
        self.assertEqual(r.stdout, f"{LOCAL}:5: rule.keys also defined in {CORE} line 3\n")

    def test_a_local_rule_names_a_step_of_the_copys_backgrounds(self):
        # #27: the copy's backgrounds file is read, so a link to its step anchor reaches it.
        good = LOCAL_TEXT.replace("kyes", "keys") + "- See [step 1](core/WORKFLOW-BACKGROUND.md#background.start).\n"
        self.put(LOCAL, good)
        r = self.run_check()
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)
        self.put(LOCAL, good.replace("#background.start", "#background.finish"))
        r = self.run_check()
        self.assertEqual(r.stdout, f"{LOCAL}:5: background.finish is not defined in core/WORKFLOW-BACKGROUND.md\n")

    def test_a_local_backgrounds_file_is_read_when_there_is_one(self):
        # #27: a local workflow may keep its own backgrounds beside it; a pointer there reaches it.
        local_bg = ".reverse-ponytail/WORKFLOW-BACKGROUND.md"
        self.put(LOCAL, LOCAL_TEXT.replace("kyes", "keys").replace(
            "**localrule.1.mat:** Adds to [rule.keys](core/WORKFLOW.md#rule.keys).",
            "**localrule.1.mat:** Adds to [rule.keys](core/WORKFLOW.md#rule.keys). "
            "Background: [step 1](WORKFLOW-BACKGROUND.md#background.start)."))
        r = self.run_check()
        self.assertEqual(r.stdout, f"{LOCAL}:3: background.start is not defined in WORKFLOW-BACKGROUND.md\n")
        self.put(local_bg, '# Local backgrounds\n\n<a id="background.start"></a>\n\n## 1. Start\n\n- **[localrule.1.mat](WORKFLOW.md#localrule.1.mat): a mat.** A case, and [nothing](#localrule.9.gone).\n')
        r = self.run_check()
        self.assertEqual(r.stdout, f"{local_bg}:7: localrule.9.gone is not defined in this file\n")

    def test_a_local_rules_pointer_is_checked_against_the_local_backgrounds(self):
        # #27: with a local backgrounds file, a local rule it backs ends with a pointer to the sections that back it.
        local_bg = ".reverse-ponytail/WORKFLOW-BACKGROUND.md"
        self.put(local_bg, '# Local backgrounds\n\n<a id="background.start"></a>\n\n## 1. Start\n\n'
                           '- **[localrule.1.mat](WORKFLOW.md#localrule.1.mat): a mat.** A case.\n')
        self.put(LOCAL, LOCAL_TEXT.replace("kyes", "keys"))
        r = self.run_check()
        self.assertEqual(r.stdout, f"{LOCAL}:3: localrule.1.mat has no pointer to its backgrounds: end it with "
                                   "Background: background.start\n")
        self.put(LOCAL, LOCAL_TEXT.replace("kyes", "keys").replace(
            "Adds to [rule.keys](core/WORKFLOW.md#rule.keys).",
            "Adds to [rule.keys](core/WORKFLOW.md#rule.keys). Background: [step 1](WORKFLOW-BACKGROUND.md#background.start)."))
        r = self.run_check()
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)

    def test_a_copy_without_its_backgrounds_file_is_named(self):
        os.remove(os.path.join(self.root, BACKGROUNDS))
        self.put(LOCAL, LOCAL_TEXT.replace("kyes", "keys"))
        r = self.run_check()
        self.assertEqual((r.returncode, r.stdout), (1, f"{BACKGROUNDS}: missing: setup writes it\n"), r.stderr)

    def test_a_failure_in_the_copy_is_not_the_projects(self):
        self.put(CORE, CORE_TEXT + "- An example key: `localrule.4.defaultbranch`.\n")
        self.put(LOCAL, LOCAL_TEXT.replace("kyes", "keys"))
        r = self.run_check()
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)

    def test_the_plugins_own_core_as_a_projects_copy(self):
        for name in ("WORKFLOW.md", "WORKFLOW-BACKGROUND.md", "CHANGES.md"):
            shutil.copy(os.path.join(ROOT, "plugin", "core", name), os.path.join(self.root, ".reverse-ponytail", "core"))
        self.put(LOCAL, LOCAL_TEXT.replace("kyes", "keys"))
        r = self.run_check()
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stdout + r.stderr)


class CoresOwnRepository(Case):
    """A repository whose plugin/core/WORKFLOW.md is the core, as reverse-ponytail's is, and keeps no copy."""

    def setUp(self):
        super().setUp()
        for path in (CORE, BACKGROUNDS, CHANGES):
            os.remove(os.path.join(self.root, path))
        self.put("plugin/core/WORKFLOW.md", "<!-- reverse-ponytail core 0.1.0 -->\n\n" + CORE_TEXT)
        self.put("plugin/core/WORKFLOW-BACKGROUND.md", BACKGROUNDS_TEXT)
        self.put("plugin/core/CHANGES.md", CHANGES_TEXT)
        self.put(LOCAL, LOCAL_TEXT.replace("core/WORKFLOW.md", "../plugin/core/WORKFLOW.md"))

    def test_its_own_files_stand_for_the_copy(self):
        r = self.run_check()
        self.assertEqual(r.stdout, f"{LOCAL}:4: rule.kyes is not defined in ../plugin/core/WORKFLOW.md\n")
        self.assertIn("key check: 4 files, 3 keys, 1 failures", r.stderr)

    def test_a_plugin_core_workflow_with_no_version_line_is_the_projects_own(self):
        self.put("plugin/core/WORKFLOW.md", CORE_TEXT)
        r = self.run_check()
        self.assertEqual(r.stdout.splitlines()[:3], [f"{CORE}: missing: setup writes it", f"{BACKGROUNDS}: missing: setup writes it",
                                                     f"{CHANGES}: missing: setup writes it"])

    def test_a_byte_order_mark_on_its_own_core(self):
        self.put("plugin/core/WORKFLOW.md", "\ufeff<!-- reverse-ponytail core 0.1.0 -->\n\n" + CORE_TEXT)
        r = self.run_check()
        self.assertEqual(r.stdout, f"{LOCAL}:4: rule.kyes is not defined in ../plugin/core/WORKFLOW.md\n")

    def test_a_copy_is_read_when_there_is_one(self):
        self.put(CORE, CORE_TEXT)
        self.put(BACKGROUNDS, BACKGROUNDS_TEXT)
        self.put(CHANGES, CHANGES_TEXT)
        self.put(LOCAL, LOCAL_TEXT)
        r = self.run_check()
        self.assertEqual(r.stdout, f"{LOCAL}:4: rule.kyes is not defined in core/WORKFLOW.md\n")

    def test_this_repository(self):
        r = subprocess.run(["sh", os.path.join(ROOT, "plugin", "bin", "check-keys")], cwd=ROOT,
                           capture_output=True, text=True, timeout=60, env=clean_env())
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)


class Command(Case):
    def test_outside_a_git_project_it_exits_2(self):
        r = self.run_check(self.bin)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("no git project here", r.stderr)

    def test_an_argument_exits_2(self):
        r = subprocess.run(["sh", os.path.join(self.bin, "check-keys"), "--staged"], cwd=self.root,
                           capture_output=True, text=True, timeout=60, env=clean_env())
        self.assertEqual(r.returncode, 2)

    def test_it_writes_no_cache_into_the_plugin(self):
        self.run_check()
        self.assertFalse(os.path.exists(os.path.join(self.bin, "__pycache__")))


if __name__ == "__main__":
    unittest.main()
