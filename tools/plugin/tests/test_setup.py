"""24g: setup's first part (#24, part 7), the skill's text read against the plugin it ships in.

Setup itself is an agent following SKILL.md, checked live in both agents; these checks keep its text
in step with the plugin: what it names is there, the keys of the core it names are defined, and a
project made as it says passes the settings check and the key check."""

import itertools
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
PLUGIN = os.path.join(ROOT, "plugin")
SETUP = os.path.join(PLUGIN, "skills", "setup")
sys.path.insert(0, os.path.join(PLUGIN, "lib"))
import keycheck  # noqa: E402
import settings  # noqa: E402


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


SKILL = read(os.path.join(SETUP, "SKILL.md"))
CORE_KEYS = {d.key for d in keycheck.definitions("core/WORKFLOW.md", read(os.path.join(PLUGIN, "core", "WORKFLOW.md")))}


def front(text):
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    return dict(line.split(": ", 1) for line in m.group(1).splitlines()) if m else {}


def settings_example(claude, codex):
    block = re.search(r"```json\n(.*?)```", SKILL, re.S).group(1)
    block = block.replace("<the command>", "make test").replace("<seconds>", "300")
    block = block.replace("<claude-docs or markdown>", claude).replace("<chatgpt-pages or markdown>", codex)
    return json.loads(block)


class Skill(unittest.TestCase):
    def test_only_the_owner_starts_it_in_either_agent(self):
        meta = front(SKILL)
        self.assertEqual(meta.get("name"), "setup")
        self.assertEqual(meta.get("disable-model-invocation"), "true")
        self.assertTrue(meta.get("description"))
        self.assertEqual(read(os.path.join(SETUP, "agents", "openai.yaml")),
                         "policy:\n  allow_implicit_invocation: false\n")

    def test_each_file_it_names_in_the_plugin_is_there(self):
        named = set(re.findall(r"<plugin>/([A-Za-z0-9_./-]+)", SKILL))
        self.assertTrue(named)
        for path in sorted(named):
            self.assertTrue(os.path.exists(os.path.join(PLUGIN, path.rstrip("/"))), path)

    def test_it_copies_every_core_file_the_plugin_carries_and_names_the_backgrounds(self):
        # #27: plugin/core/ holds the rules, their backgrounds and the changelog; setup copies each, and the
        # AGENTS.md block tells a Codex session where the backgrounds are without loading them.
        carried = sorted(os.listdir(os.path.join(PLUGIN, "core")))
        self.assertIn("WORKFLOW-BACKGROUND.md", carried)
        step = next(line for line in SKILL.split("\n") if line.startswith("1. `.assent/core/WORKFLOW.md`"))
        for name in carried:
            self.assertIn(f"`.assent/core/{name}`", step)
        block = SKILL[SKILL.index("7. `AGENTS.md`"):SKILL.index("8. `.assent/settings.local.json`")]
        self.assertIn("`.assent/core/WORKFLOW-BACKGROUND.md`", block)

    def test_it_copies_the_license_beside_the_core(self):
        step = next(line for line in SKILL.split("\n") if line.startswith("1. `.assent/core/WORKFLOW.md`"))
        self.assertIn("`.assent/core/LICENSE`", step)
        self.assertIn("copied from `<plugin>/LICENSE`", step)

    def test_it_offers_each_plan_doc_adapter_the_plugin_carries(self):
        for kind, name in settings.ADAPTER_KEYS:
            if kind == "plandoc":
                self.assertIn(f"`{name}`", SKILL)

    def test_each_core_key_it_names_is_defined_and_it_defines_none(self):
        refs = keycheck.references("SKILL.md", SKILL)
        self.assertTrue(refs)
        self.assertEqual(sorted({r.key for r in refs} - CORE_KEYS), [])
        self.assertEqual(keycheck.definitions("SKILL.md", SKILL), [])


COPY = os.path.join(PLUGIN, "scripts", "assent-copy")


@unittest.skipUnless(shutil.which("bash"), "bash is not on PATH")
class Copy(unittest.TestCase):
    """The script setup copies with in Claude Code, which asks before a cp from the plugin's folder even with cp allowed (#107)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self.tmp.name)
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        subprocess.run(["git", "init", "-q", self.root], check=True, timeout=60, env=env)

    def tearDown(self):
        self.tmp.cleanup()

    def copy(self, src, dest, cwd=None):
        return subprocess.run(["bash", COPY, src, dest], cwd=cwd or self.root, capture_output=True, text=True,
                              timeout=60, env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")})

    def files(self):
        return sorted(os.path.relpath(os.path.join(d, n), self.root) for d, _, ns in os.walk(self.root)
                      if ".git" not in os.path.relpath(d, self.root).split(os.sep) for n in ns)

    def test_the_skill_names_it_and_the_plugin_carries_it(self):
        self.assertIn('`"<plugin>/scripts/assent-copy" <file in the plugin> <destination>`', SKILL)
        self.assertTrue(os.access(COPY, os.X_OK))
        # The mode git records is what an installed plugin gets; this drive shows every file as executable.
        mode = subprocess.run(["git", "-C", ROOT, "ls-files", "-s", "plugin/scripts/assent-copy"],
                              capture_output=True, text=True, timeout=60).stdout.split(" ")[0]
        self.assertEqual(mode, "100755", "plugin/scripts/assent-copy is not executable in git")

    def test_it_copies_byte_for_byte_into_a_folder_or_to_a_name(self):
        for src, dest, at in (("core/WORKFLOW.md", ".assent/core/", ".assent/core/WORKFLOW.md"),
                              ("templates/WORKFLOW.md", ".assent/WORKFLOW.md", ".assent/WORKFLOW.md"),
                              ("adapters/testrun-command.md", ".assent/core", ".assent/core/testrun-command.md")):
            r = self.copy(src, dest)
            self.assertEqual(r.returncode, 0, r.stderr)
            with open(os.path.join(PLUGIN, src), "rb") as a, open(os.path.join(self.root, at), "rb") as b:
                self.assertEqual(a.read(), b.read(), src)

    def test_from_a_subfolder_it_copies_from_the_projects_top(self):
        os.makedirs(os.path.join(self.root, "sub"))
        r = self.copy("core/CHANGES.md", ".assent/core/", cwd=os.path.join(self.root, "sub"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.files(), [os.path.join(".assent", "core", "CHANGES.md")])

    def test_a_destination_starting_with_a_dash_is_a_name(self):
        r = self.copy("core/CHANGES.md", "-x")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.files(), ["-x"])

    def test_outside_a_git_project_it_copies_nothing(self):
        with tempfile.TemporaryDirectory() as away:
            r = self.copy("core/CHANGES.md", "x", cwd=away)
            self.assertEqual((r.returncode, r.stderr, os.listdir(away)),
                             (1, "assent-copy: no git project here\n", []))

    def test_it_never_overwrites(self):
        self.copy("core/CHANGES.md", "CHANGES.md")
        with open(os.path.join(self.root, "CHANGES.md"), "w", encoding="utf-8") as f:
            f.write("the project's own\n")
        r = self.copy("core/CHANGES.md", "CHANGES.md")
        self.assertEqual((r.returncode, r.stderr), (1, "assent-copy: CHANGES.md: already there; setup never overwrites\n"))
        self.assertEqual(read(os.path.join(self.root, "CHANGES.md")), "the project's own\n")

    def test_it_takes_no_path_that_leaves_either_folder(self):
        for src, dest, what in (("../README.md", "x", "../README.md: not a path inside the plugin's folder"),
                                ("/etc/hostname", "x", "/etc/hostname: not a path inside the plugin's folder"),
                                ("core/../../README.md", "x", "core/../../README.md: not a path inside the plugin's folder"),
                                ("core/WORKFLOW.md", "../x", "../x: not a path inside the project"),
                                ("core/WORKFLOW.md", "/tmp/x", "/tmp/x: not a path inside the project"),
                                ("core/nosuch.md", "x", "core/nosuch.md: the plugin holds no such file"),
                                ("core", "x", "core: the plugin holds no such file")):
            r = self.copy(src, dest)
            self.assertEqual((r.returncode, r.stderr), (1, f"assent-copy: {what}\n"), (src, dest))
        self.assertEqual(self.files(), [])


class Project(unittest.TestCase):
    """A project made as the skill says, for each pair of plan docs, passes both checks."""

    def make(self, tmp, claude, codex):
        root = os.path.join(tmp, f"{claude}-{codex}")
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        subprocess.run(["git", "init", "-q", root], check=True, timeout=60, env=env)
        adapters = os.path.join(root, ".assent", "core", "adapters")
        os.makedirs(adapters)
        for name in os.listdir(os.path.join(PLUGIN, "core")):
            shutil.copy(os.path.join(PLUGIN, "core", name), os.path.join(root, ".assent", "core"))
        for name in {"testrun-command", f"plandoc-{claude}", f"plandoc-{codex}"}:
            shutil.copy(os.path.join(PLUGIN, "adapters", name + ".md"), adapters)
        shutil.copy(os.path.join(PLUGIN, "templates", "WORKFLOW.md"), os.path.join(root, ".assent"))
        with open(os.path.join(root, ".assent", "settings.json"), "w", encoding="utf-8") as f:
            json.dump(settings_example(claude, codex), f)
        return root, env

    def test_the_lines_it_adds_name_files_it_writes(self):
        claude, agents = re.findall(r"```markdown\n(.*?)```", SKILL, re.S)
        with tempfile.TemporaryDirectory() as tmp:
            root, _ = self.make(tmp, "claude-docs", "markdown")
            local = settings.LOCAL
            imports = [line.strip()[1:] for line in claude.replace("<name>", "claude-docs").splitlines()
                       if line.strip().startswith("@")]
            self.assertEqual(imports[0], ".assent/core/LOOP.md")
            self.assertIn(settings.COMMITTED, imports)
            self.assertIn("\n   1. `.assent/core/LOOP.md`", agents)
            named = set(re.findall(r"`(\.assent/[^`]*)`", agents))
            self.assertTrue(named)
            for path in sorted(set(imports) | named):
                if path != local:
                    self.assertTrue(os.path.exists(os.path.join(root, path)), path)
        self.assertIn(f"`.gitignore`: the line `{local}`", SKILL)

    def test_its_end_says_what_the_hook_does_at_each_session_start(self):
        end = SKILL[SKILL.index("## 6. The end"):]
        for agent in ("In Claude Code:", "In Codex:"):
            line = next(l for l in end.splitlines() if l.startswith("- " + agent))
            self.assertIn("replace", line, agent)
            self.assertIn("note", line, agent)

    def test_the_cores_own_repository_is_told_as_the_loading_hook_tells_it(self):
        marker = re.search(r"`plugin/core/WORKFLOW.md` opens with `([^`]+)`", SKILL).group(1)
        self.assertTrue(read(os.path.join(PLUGIN, "core", "WORKFLOW.md")).startswith(marker))
        self.assertIn(f'"{marker}"', read(os.path.join(PLUGIN, "lib", "load.py")))

    def test_each_script_it_runs_is_the_plugins_and_is_run_by_its_path_in_claude_code(self):
        # No bash or sh before it: "don't ask again" then covers every copy, not the one command (#107).
        names = re.findall(r'`"<plugin>/scripts/([^"]*)"', SKILL)
        self.assertEqual(sorted(names), ["assent-copy", "check-keys", "check-settings"])
        self.assertEqual(sorted(os.listdir(os.path.join(PLUGIN, "scripts"))), sorted(names))
        self.assertNotIn('bash "<plugin>', SKILL)

    def test_the_plugin_has_no_bin_folder(self):
        # claude.ai and Cowork install no plugin that has one (#107).
        self.assertFalse(os.path.exists(os.path.join(PLUGIN, "bin")))
        self.assertNotIn("bin/", SKILL)

    def test_it_starts_the_commands_through_the_launcher_in_codex(self):
        # Codex runs a command's sh entry point, and on Windows run.ps1: never python3 or py -3 (#17).
        self.assertIn('in Codex `sh "<plugin>/scripts/check-settings"` and `sh "<plugin>/scripts/check-keys"`', SKILL)
        self.assertEqual(SKILL.count('`powershell -NoProfile -ExecutionPolicy Bypass -File "<plugin>/hooks/run.ps1"'), 1)
        for name in ("check-settings", "check-keys"):
            for text in (SKILL, read(os.path.join(PLUGIN, "lib", name + ".py"))):
                self.assertNotIn("python3 ", text)
                self.assertNotIn("py -3", text)

    def test_it_asks_the_spellings(self):
        self.assertIn("c. The git and gh this machine has.", SKILL)
        self.assertIn("`command -v git git.exe gh gh.exe`", SKILL)
        self.assertIn("the spellings named in c,", SKILL)

    def test_it_offers_a_project_set_up_before_the_loop_file_its_import_line(self):  # #94
        have = SKILL[SKILL.index("## 2. "):SKILL.index("## 3. ")]
        line = next((l for l in have.splitlines() if "that imports `.assent/core/WORKFLOW.md`" in l), "")
        self.assertIn("where the copy holds a `LOOP.md` whose first line names the copy's version", line)
        self.assertIn("offer to change that one line to `@.assent/core/LOOP.md`", line)
        self.assertIn("offer the block step 4 gives, whatever `CLAUDE.md` imports", line)

    def test_it_moves_a_project_of_the_former_name(self):  # #102: what is looked at first, each step in order, each stop
        parts = ["Offer to move it, before anything else. Look first, and change nothing:",
                 "Where a `.assent/` is there, stop.",
                 "One that holds `settings.local.json` alone was left by another branch",
                 "`git ls-files --others --ignored --exclude-standard -- .reverse-ponytail`",
                 "Where git tracks `settings.local.json`, say so",
                 "On a no, stop:",
                 "1. The ignore rules, first,", "and the old one stays",
                 "Where it holds none,", "`.assent/settings.local.json` is added to it", "Nothing in `.git` is changed.",
                 "2. The folder: `git mv .reverse-ponytail .assent`",
                 "3. `CLAUDE.md`, `.claude/CLAUDE.md` and `AGENTS.md`",
                 "4. `.assent/WORKFLOW.md` and `.assent/WORKFLOW-BACKGROUND.md`",
                 "\"Proposed for core: reverse-ponytail#N.\" stays",
                 "5. The check: `git check-ignore` names each file listed at first",
                 "name each other file that holds `reverse-ponytail`",
                 "one git ignores too, such as `CLAUDE.local.md`, as no diff shows a change there",
                 "6. Name the files to commit together", "it is not to be committed there",
                 "everyone who works on the project replaces the old plugin before they take in that commit",
                 "Then list each file of step 4"]
        places = [SKILL.find(p) for p in parts]
        self.assertNotIn(-1, places, "a step or a stop is missing: " + "; ".join(p for p, at in zip(parts, places) if at < 0))
        self.assertEqual(places, sorted(places))

    def test_it_names_no_guard(self):  # #34, T6
        for word in ("gates", "rule-only", "assent-guards", "git-hooks", "guard"):
            self.assertNotIn(word, SKILL)
        self.assertNotIn("gates", settings_example("claude-docs", "chatgpt-pages"))

    def test_it_passes_the_settings_check_and_the_key_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            for claude, codex in itertools.product(("claude-docs", "markdown"), ("chatgpt-pages", "markdown")):
                root, env = self.make(tmp, claude, codex)
                for check in ("check-settings", "check-keys"):
                    r = subprocess.run(["sh", os.path.join(PLUGIN, "scripts", check)], cwd=root,
                                       capture_output=True, text=True, timeout=60, env=env)
                    self.assertEqual(r.returncode, 0, f"{claude}, {codex}, {check}: {r.stdout}{r.stderr}")


if __name__ == "__main__":
    unittest.main()
