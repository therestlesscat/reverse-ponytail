"""24e: the loading hook, in bash and in PowerShell, given a project (#24, part 6); #26: the copy's
replacement (part 1) and the note on which guards hold (part 2).

Each case runs on both sides: bash where it is, and Windows PowerShell where `powershell.exe` and
`wslpath` are (WSL on Windows), its projects in the Windows temporary folder so Windows' git reads
them. Both sides must hand the same text."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
HOOKS = os.path.join(ROOT, "plugin", "hooks")
COPY, LOCAL = ".reverse-ponytail/core/WORKFLOW.md", ".reverse-ponytail/WORKFLOW.md"
SET, LOCALSET = ".reverse-ponytail/settings.json", ".reverse-ponytail/settings.local.json"
ADAPTERS = ".reverse-ponytail/core/adapters/"
SETUP = "run reverse-ponytail's setup ($reverse-ponytail:setup)"
HEAD = "reverse-ponytail: this project's workflow, handed whole at the session's start. Each file follows its own heading line.\n"
SETTINGS = {"adapters": {"testrun": {"name": "command", "command": "make test", "timeout": 60},
                         "plandoc": {"claude": {"name": "claude-docs"}, "codex": {"name": "chatgpt-pages"}}}}
with open(os.path.join(ROOT, "plugin", "core", "WORKFLOW.md"), encoding="utf-8") as _f:
    CORE_LINE = _f.readline()  # the plugin's own version line, so the copy is never replaced here (#26)
FILES = {
    COPY: CORE_LINE + "\n# The loop\n\n- <a id=\"rule.keys\"></a>**rule.keys:** Keys.\n",
    ADAPTERS + "testrun-command.md": "Run the test command.\n",
    ADAPTERS + "plandoc-chatgpt-pages.md": "Write the plan in a page.\n",
    ADAPTERS + "plandoc-claude-docs.md": "Write the plan in a doc.\n",
    LOCAL: "# Local workflow\n\nThe code word is HERON-4.\n",
    SET: json.dumps(SETTINGS, indent=2) + "\n",
    LOCALSET: '{"commands": {"git": ["git", "git.exe"]}}\n',
}
# Every guard in place, so the note is its one line (#26, part 2).
GUARD_FILES = {".claude/settings.json": "{}\n", ".claude/settings.local.json": "{}\n",
               ".codex/rules/reverse-ponytail.rules": "# rules\n"}
GIT_HOOK = "#!/bin/sh\n# reverse-ponytail git hook 0.1.0-dev.50\nexit 0\n"  # its marker line as setup writes it
GATE = "reverse-ponytail guards: a commit, a push or a write to GitHub waits at your permission prompt for the owner (gates: ask)"
HOLDS = "; forbidden commands are refused; git's commit-msg and pre-push hooks are in place."
GUARDS_CC = GATE + HOLDS
GUARDS_CODEX = GATE + ", unless approvals go to Codex's reviewer agent, which then answers the gate" + HOLDS


def clean_env():
    return {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "PLUGIN_", "CLAUDE"))}


def text(*paths, notes=(), files=FILES):
    """The text the hook hands: its heading, each note, then each file under its heading line."""
    out = HEAD + f"\n{GUARDS_CODEX}\n" + "".join(f"\nreverse-ponytail: {n}\n" for n in notes)
    return out + "".join(f"\n===== {p} =====\n\n{files[p]}" for p in paths)


def windows_temp():
    if not (shutil.which("powershell.exe") and shutil.which("wslpath")):
        return None
    r = subprocess.run(["powershell.exe", "-NoProfile", "-Command", "[System.IO.Path]::GetTempPath()"],
                       capture_output=True, text=True, timeout=60)
    return subprocess.run(["wslpath", "-u", r.stdout.strip()], capture_output=True, text=True,
                          timeout=60).stdout.strip() or None


class Bash(unittest.TestCase):
    """Each case, on the bash side."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=self.temp_dir())
        self.root = os.path.join(os.path.realpath(self.tmp.name), "project")
        os.makedirs(os.path.join(self.root, "sub"))
        subprocess.run(["git", "init", "-q", self.root], check=True, timeout=60, env=clean_env())
        for path, body in dict(FILES, **GUARD_FILES).items():
            self.put(path, body)
        for name in ("commit-msg", "pre-push"):
            self.put(".git/hooks/" + name, GIT_HOOK)
            os.chmod(os.path.join(self.root, ".git", "hooks", name), 0o755)

    def tearDown(self):
        self.tmp.cleanup()

    def temp_dir(self):
        return None

    def put(self, path, body, raw=False):
        full = os.path.join(self.root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as f:
            f.write(body if raw else body.encode("utf-8"))

    def drop(self, path):
        os.remove(os.path.join(self.root, path))

    def stdin(self, cwd):
        return json.dumps({"session_id": "s", "hook_event_name": "SessionStart", "source": "startup", "cwd": cwd})

    check = 'run sh "/plugin/bin/check-settings" in the project'  # the settings check as Codex runs it (#17)

    def run_hook(self, cwd=None, plugin_root="/plugin", claude_plugin_root=None, here=ROOT, stdin=None):
        """The hook run as Codex runs it: PLUGIN_ROOT and CLAUDE_PLUGIN_ROOT both set to the plugin's folder."""
        env = clean_env()
        if plugin_root:
            env["PLUGIN_ROOT"] = plugin_root
        if plugin_root or claude_plugin_root:
            env["CLAUDE_PLUGIN_ROOT"] = claude_plugin_root or plugin_root
        return subprocess.run(["bash", os.path.join(HOOKS, "load.sh")],
                              input=self.stdin(cwd or self.root) if stdin is None else stdin,
                              capture_output=True, text=True, timeout=60, env=env, cwd=here)

    def handed(self, **kwargs):
        r = self.run_hook(**kwargs)
        self.assertEqual(r.returncode, 0, r.stderr)
        if not r.stdout:
            return None
        out = json.loads(r.stdout)["hookSpecificOutput"]
        self.assertEqual(out["hookEventName"], "SessionStart")
        return out["additionalContext"]

    def test_a_project_is_handed_whole_in_order_from_a_subfolder(self):
        self.assertEqual(self.handed(cwd=os.path.join(self.root, "sub")),
                         text(COPY, ADAPTERS + "testrun-command.md",
                              ADAPTERS + "plandoc-chatgpt-pages.md", LOCAL, SET, LOCALSET))

    def test_a_missing_copy_is_named_and_the_rest_handed(self):
        self.drop(COPY)
        self.assertEqual(self.handed(), text(
            ADAPTERS + "testrun-command.md", ADAPTERS + "plandoc-chatgpt-pages.md",
            LOCAL, SET, LOCALSET, notes=[f"{COPY}, the copy of the core, is missing: {SETUP}."]))

    def test_settings_that_are_not_json_are_named_and_the_core_still_handed(self):
        self.put(LOCALSET, '{"adapters": ')
        self.assertEqual(self.handed(), text(
            COPY, LOCAL, notes=[f"{LOCALSET} is not a JSON object, so the settings were not read: {self.check}."]))

    def test_a_broken_committed_file_beside_a_good_local_one_hands_neither(self):
        self.put(SET, '{"adapters": ')
        self.assertEqual(self.handed(), text(
            COPY, LOCAL, notes=[f"{SET} is not a JSON object, so the settings were not read: {self.check}."]))

    def test_a_missing_adapter_and_local_workflow_are_named(self):
        self.drop(ADAPTERS + "testrun-command.md")
        self.drop(LOCAL)
        self.assertEqual(self.handed(), text(
            COPY, ADAPTERS + "plandoc-chatgpt-pages.md", SET, LOCALSET, notes=[
                f"{ADAPTERS}testrun-command.md, the testrun adapter the settings choose, is missing: {SETUP}.",
                f"{LOCAL}, the local workflow, is missing: {SETUP}."]))

    def test_the_local_settings_choose_over_the_committed_ones(self):
        self.put(LOCALSET, '{"adapters": {"plandoc": {"codex": {"name": "claude-docs"}}}}\n')
        files = dict(FILES, **{LOCALSET: '{"adapters": {"plandoc": {"codex": {"name": "claude-docs"}}}}\n'})
        self.assertEqual(self.handed(), text(
            COPY, ADAPTERS + "testrun-command.md", ADAPTERS + "plandoc-claude-docs.md",
            LOCAL, SET, LOCALSET, files=files))

    def test_an_adapter_name_that_is_a_path_is_not_read(self):
        self.put(SET, json.dumps({"adapters": {"testrun": {"name": "../../WORKFLOW"}}}))
        files = dict(FILES, **{SET: json.dumps({"adapters": {"testrun": {"name": "../../WORKFLOW"}}})})
        self.assertEqual(self.handed(), text(COPY, LOCAL, SET, LOCALSET, files=files))

    def test_no_settings_files_hand_no_adapter(self):
        self.drop(SET)
        self.drop(LOCALSET)
        self.assertEqual(self.handed(), text(COPY, LOCAL))

    def test_a_byte_order_mark_is_not_handed(self):
        self.put(LOCAL, b"\xef\xbb\xbf" + FILES[LOCAL].encode(), raw=True)
        self.put(SET, b"\xef\xbb\xbf" + FILES[SET].encode(), raw=True)
        self.assertEqual(self.handed(), text(
            COPY, ADAPTERS + "testrun-command.md",
            ADAPTERS + "plandoc-chatgpt-pages.md", LOCAL, SET, LOCALSET))

    def test_text_that_is_not_ascii_is_handed_as_it_is(self):
        files = dict(FILES, **{LOCAL: "# Local workflow\n\nThe code word is HÉRON-4 — été.\n"})
        self.put(LOCAL, files[LOCAL])
        self.assertEqual(self.handed(), text(
            COPY, ADAPTERS + "testrun-command.md",
            ADAPTERS + "plandoc-chatgpt-pages.md", LOCAL, SET, LOCALSET, files=files))

    def test_without_plugin_root_it_hands_only_the_note_as_in_claude_code(self):
        r = self.run_hook(plugin_root=None, claude_plugin_root="/plugin")
        self.assertEqual((r.returncode, r.stdout.splitlines()), (0, [GUARDS_CC]), r.stderr)

    def test_a_plugin_root_that_is_not_this_plugins_hands_only_the_note(self):
        r = self.run_hook(plugin_root="/elsewhere", claude_plugin_root="/plugin")
        self.assertEqual((r.returncode, r.stdout.splitlines()), (0, [GUARDS_CC]), r.stderr)

    def same_folder_two_ways(self):
        sub = os.path.join(self.root, "sub")
        return sub, sub + "/."

    def test_the_plugins_folder_spelled_two_ways_still_hands_the_project(self):
        plugin_root, claude_plugin_root = self.same_folder_two_ways()
        self.assertEqual(self.handed(plugin_root=plugin_root, claude_plugin_root=claude_plugin_root), text(
            COPY, ADAPTERS + "testrun-command.md", ADAPTERS + "plandoc-chatgpt-pages.md", LOCAL, SET, LOCALSET))

    def test_settings_that_are_empty_null_or_a_list_are_not_read(self):
        for body in ("", "null", "[]"):
            self.put(LOCALSET, body)
            self.assertEqual(self.handed(), text(COPY, LOCAL, notes=[
                f"{LOCALSET} is not a JSON object, so the settings were not read: {self.check}."]), body)

    def test_a_local_entry_that_is_not_an_object_takes_the_adapter_away(self):
        body = '{"adapters": {"plandoc": {"codex": {"name": 5}}, "testrun": "command"}}\n'
        self.put(LOCALSET, body)
        self.assertEqual(self.handed(), text(COPY, LOCAL, SET, LOCALSET, files=dict(FILES, **{LOCALSET: body})))

    def test_keys_are_matched_with_their_case(self):
        body = json.dumps({"adapters": {"Plandoc": {"codex": {"name": "chatgpt-pages"}}, "testrun": {"Name": "command"}}})
        self.put(SET, body)
        self.assertEqual(self.handed(), text(COPY, LOCAL, SET, LOCALSET, files=dict(FILES, **{SET: body})))

    def test_input_with_no_cwd_reads_the_hooks_own_folder(self):
        r = self.run_hook(here=os.path.join(self.root, "sub"), stdin="{}")
        self.assertEqual(json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"], text(
            COPY, ADAPTERS + "testrun-command.md",
            ADAPTERS + "plandoc-chatgpt-pages.md", LOCAL, SET, LOCALSET))

    def test_a_folder_that_is_no_project_is_handed_nothing(self):
        shutil.rmtree(os.path.join(self.root, ".reverse-ponytail"))
        self.assertIsNone(self.handed())

    def test_the_cores_own_repository_hands_its_root_core_and_no_adapter(self):
        core = "<!-- reverse-ponytail core 0.1.0 -->\n\n" + FILES[COPY]
        self.put("WORKFLOW.md", core)
        self.drop(COPY)
        self.assertEqual(self.handed(), text("WORKFLOW.md", LOCAL, SET, LOCALSET, files=dict(FILES, **{"WORKFLOW.md": core})))

    def test_a_copy_wins_over_a_root_core(self):
        self.put("WORKFLOW.md", "<!-- reverse-ponytail core 0.1.0 -->\n\nThe root.\n")
        self.assertEqual(self.handed(), text(
            COPY, ADAPTERS + "testrun-command.md",
            ADAPTERS + "plandoc-chatgpt-pages.md", LOCAL, SET, LOCALSET))

    def test_a_root_workflow_with_no_version_line_is_no_core(self):
        self.put("WORKFLOW.md", "# The project's own\n")
        self.drop(COPY)
        got = self.handed() or ""
        self.assertNotIn("The project's own", got)
        self.assertIn(f"{COPY}, the copy of the core, is missing", got)


@unittest.skipUnless(windows_temp(), "Windows PowerShell is not reachable from here")
class PowerShell(Bash):
    """Each case, on the PowerShell side, in Windows PowerShell 5.1."""

    check = 'run powershell -NoProfile -ExecutionPolicy Bypass -File "/plugin/hooks/run.ps1" check-settings in the project'

    def temp_dir(self):
        return windows_temp()

    def same_folder_two_ways(self):
        sub = self.win(os.path.join(self.root, "sub"))
        return sub, sub.replace("\\", "/").upper() + "/"

    def win(self, path):
        return subprocess.run(["wslpath", "-w", path], capture_output=True, text=True, timeout=60).stdout.strip()

    def run_hook(self, cwd=None, plugin_root="/plugin", claude_plugin_root=None, here=ROOT, stdin=None):
        env = dict(clean_env(), WSLENV="PLUGIN_ROOT:CLAUDE_PLUGIN_ROOT")
        if plugin_root:
            env["PLUGIN_ROOT"] = plugin_root
        if plugin_root or claude_plugin_root:
            env["CLAUDE_PLUGIN_ROOT"] = claude_plugin_root or plugin_root
        return subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                               self.win(os.path.join(HOOKS, "load.ps1"))],
                              input=self.stdin(self.win(cwd or self.root)) if stdin is None else stdin,
                              capture_output=True, text=True, encoding="utf-8", timeout=120, env=env, cwd=here)


class Replace(unittest.TestCase):
    """#26, part 1: a newer core replaces the copy, in both agents, on the bash side. Each case runs a
    copy of the hook from a throwaway plugin folder whose core carries the version the case needs."""

    CHANGES = ".reverse-ponytail/core/CHANGES.md"
    LOG = "# Changes\n\n## 0.2.0\n\nNew in 0.2.0.\n\n## 0.1.0\n\nThe first.\n"
    RUN, DOC, GONE = (ADAPTERS + n for n in ("testrun-command.md", "plandoc-claude-docs.md", "gone.md"))

    def temp_dir(self):
        return None

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=self.temp_dir())
        base = os.path.realpath(self.tmp.name)
        self.root, self.plugin = os.path.join(base, "project"), os.path.join(base, "plugin")
        os.makedirs(os.path.join(self.plugin, "hooks"))
        for name in ("load.sh", "load.ps1"):
            shutil.copy(os.path.join(HOOKS, name), os.path.join(self.plugin, "hooks", name))
        os.makedirs(self.root)
        subprocess.run(["git", "init", "-q", self.root], check=True, timeout=60, env=clean_env())

    def tearDown(self):
        self.unblock()
        self.tmp.cleanup()

    @staticmethod
    def core(version, body):
        return (f"<!-- reverse-ponytail core {version} -->\n\n" if version else "") + body

    def write(self, folder, path, body):
        full = os.path.join(folder, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8", newline="\n") as f:
            f.write(body)

    def read(self, path):
        full = os.path.join(self.root, path)
        if not os.path.exists(full):
            return None
        with open(full, encoding="utf-8") as f:
            return f.read()

    def versions(self, carry, have):
        """The plugin carries core `carry`; the project's copy is core `have`."""
        for path, body in (("core/WORKFLOW.md", self.core(carry, "New rules.\n")), ("core/CHANGES.md", self.LOG),
                           ("adapters/testrun-command.md", "New run.\n"), ("adapters/plandoc-claude-docs.md", "New doc.\n"),
                           ("adapters/plandoc-markdown.md", "New markdown.\n")):
            self.write(self.plugin, path, body)
        for path, body in ((COPY, self.core(have, "Old rules.\n")), (self.CHANGES, "Old changes.\n"), (self.RUN, "Old run.\n"),
                           (self.DOC, "Old doc.\n"), (self.GONE, "Gone.\n"), (LOCAL, "# Local workflow\n")):
            self.write(self.root, path, body)
        for path, body in GUARD_FILES.items():
            self.write(self.root, path, body)
        for name in ("commit-msg", "pre-push"):
            self.write(self.root, ".git/hooks/" + name, GIT_HOOK)
            os.chmod(os.path.join(self.root, ".git", "hooks", name), 0o755)

    def old(self):
        return {COPY: self.read(COPY), self.CHANGES: "Old changes.\n", self.RUN: "Old run.\n", self.DOC: "Old doc.\n",
                self.GONE: "Gone.\n", ADAPTERS + "plandoc-markdown.md": None}

    def project(self):
        return {p: self.read(p) for p in self.old()}

    def env(self, codex):
        env = dict(clean_env(), CLAUDE_PLUGIN_ROOT=self.plugin)
        if codex:
            env["PLUGIN_ROOT"] = self.plugin
        return env

    def run_hook(self, codex=False, cwd=None, **extra):
        return subprocess.run(["bash", os.path.join(self.plugin, "hooks", "load.sh")],
                              input=json.dumps(dict(cwd=cwd or self.root, **extra)), capture_output=True, text=True,
                              timeout=60, env=self.env(codex))

    def note(self, codex=False, **kwargs):
        """Everything the hook says: in Claude Code its lines, in Codex the text it hands."""
        r = self.run_hook(codex, **kwargs)
        self.assertEqual(r.returncode, 0, r.stderr)
        if codex:
            return json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]
        return r.stdout.splitlines()

    def said(self, codex=False, **kwargs):
        """What the hook says past the note's first line, which is the one line of every guard holding."""
        lines = self.note(codex, **kwargs)
        if codex:
            return lines
        self.assertEqual(lines[:1], [GUARDS_CC])
        return lines[1:]

    def block(self, path):
        """Make `path`'s folder take no new file, so a replacement stops there."""
        self.blocked = os.path.dirname(os.path.join(self.root, path))
        os.chmod(self.blocked, 0o555)

    def unblock(self):
        if getattr(self, "blocked", None):
            os.chmod(self.blocked, 0o755)
            self.blocked = None

    def went(self, have, carry):
        return (f"reverse-ponytail: the copy of the core went from {have} to {carry} and is uncommitted: commit it on its "
                f"own, \"core {have} to {carry}\", on the owner's yes, staged by path.")

    def test_a_newer_core_replaces_the_copy_and_the_adapters_it_has(self):
        self.versions("0.2.0", "0.1.0")
        self.assertEqual(self.said(), [self.went("0.1.0", "0.2.0"),
                                       "reverse-ponytail: the changes from 0.1.0 to 0.2.0, from the copy's CHANGES.md:",
                                       "## 0.2.0", "", "New in 0.2.0.",
                                       "reverse-ponytail: if the core in your context is still 0.1.0, it was read before the replacement: "
                                       "before any other work, ask the owner for a /clear, so this session reads core 0.2.0."])
        self.assertEqual(self.project(), {COPY: self.core("0.2.0", "New rules.\n"), self.CHANGES: self.LOG,
                                          self.RUN: "New run.\n", self.DOC: "New doc.\n", self.GONE: "Gone.\n",
                                          ADAPTERS + "plandoc-markdown.md": None})
        left = [n for _, _, names in os.walk(os.path.join(self.root, ".reverse-ponytail")) for n in names if n.endswith(".tmp")]
        self.assertEqual(left, [])

    @unittest.skipUnless(shutil.which("jq"), "jq is not installed")
    def test_in_codex_the_new_copy_is_handed_after_its_line(self):
        self.versions("0.2.0", "0.1.0")
        got = self.said(codex=True)
        self.assertIn(self.went("0.1.0", "0.2.0"), got)
        self.assertIn("New rules.", got)
        self.assertNotIn("Old rules.", got)
        self.assertNotIn("/clear", got)
        self.assertIn("New in 0.2.0.", got)

    def test_versions_are_compared_as_numbers(self):
        self.versions("0.10.0", "0.9.0")
        self.assertEqual(self.said()[0], self.went("0.9.0", "0.10.0"))
        self.assertEqual(self.read(COPY), self.core("0.10.0", "New rules.\n"))

    def test_an_older_plugin_changes_nothing_and_says_so(self):
        self.versions("0.9.0", "0.10.0")
        before = self.project()
        self.assertEqual(self.said(), ["reverse-ponytail: this project's core is 0.10.0; this agent's plugin carries 0.9.0: "
                                       "update reverse-ponytail in this agent."])
        self.assertEqual(self.project(), before)

    def test_the_same_version_says_nothing(self):
        self.versions("0.2.0", "0.2.0")
        before = self.project()
        self.assertEqual(self.said(), [])
        self.assertEqual(self.project(), before)

    def test_a_copy_with_no_version_line_is_named_and_left(self):
        self.versions("0.2.0", None)
        before = self.project()
        self.assertEqual(self.said(), [f"reverse-ponytail: {COPY} has no version line, so its version cannot be read: "
                                       "run reverse-ponytail's setup (/reverse-ponytail:setup)."])
        self.assertEqual(self.project(), before)

    def test_a_write_that_fails_leaves_the_old_version_and_the_next_start_finishes(self):
        self.versions("0.2.0", "0.1.0")
        self.block(self.DOC)
        self.assertEqual(self.said(), [f"reverse-ponytail: the copy of the core was not replaced from 0.1.0 to 0.2.0: {self.DOC} "
                                       "could not be written. It is tried again at the next session start."])
        self.assertEqual(self.read(COPY), self.core("0.1.0", "Old rules.\n"))
        left = [n for _, _, names in os.walk(os.path.join(self.root, ".reverse-ponytail")) for n in names if n.endswith(".tmp")]
        self.assertEqual(left, [])
        self.unblock()
        self.assertEqual(self.said()[0], self.went("0.1.0", "0.2.0"))
        self.assertEqual((self.read(COPY), self.read(self.DOC)), (self.core("0.2.0", "New rules.\n"), "New doc.\n"))

    def test_the_cores_own_repository_replaces_nothing(self):
        self.versions("0.2.0", "0.1.0")
        os.remove(os.path.join(self.root, COPY))
        self.write(self.root, "WORKFLOW.md", self.core("0.1.0", "The root.\n"))
        self.assertEqual(self.said(), [])
        self.assertEqual(self.read("WORKFLOW.md"), self.core("0.1.0", "The root.\n"))

    def test_without_jq_the_copy_is_still_replaced(self):
        self.versions("0.2.0", "0.1.0")
        bin_dir = os.path.join(self.tmp.name, "bin")
        os.makedirs(bin_dir)
        for tool in ("bash", "cat", "cp", "dirname", "git", "head", "mv", "rm", "sed", "tr", "awk", "wc", "grep"):
            os.symlink(shutil.which(tool), os.path.join(bin_dir, tool))
        r = subprocess.run([os.path.join(bin_dir, "bash"), os.path.join(self.plugin, "hooks", "load.sh")], input="{}",
                           capture_output=True, text=True, timeout=60, cwd=self.root,
                           env=dict(self.env(codex=True), PATH=bin_dir))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(self.went("0.1.0", "0.2.0"), r.stdout.splitlines())
        self.assertEqual(self.read(COPY), self.core("0.2.0", "New rules.\n"))


    # The note (#26, part 2).

    def test_the_note_is_one_line_when_every_guard_holds(self):
        self.versions("0.2.0", "0.2.0")
        self.assertEqual(self.note(), [GUARDS_CC])

    def test_in_codex_the_note_comes_first_and_names_the_reviewer_agent(self):
        self.versions("0.2.0", "0.2.0")
        self.assertTrue(self.note(codex=True).startswith(HEAD + f"\n{GUARDS_CODEX}\n"))

    def test_rule_only_is_read_from_settings_json(self):
        self.versions("0.2.0", "0.2.0")
        self.write(self.root, SET, '{"gates": "rule-only"}\n')
        self.assertEqual(self.note(), ["reverse-ponytail guards: a commit, a push or a write to GitHub rests on the core's rules "
                                       "(gates: rule-only)" + HOLDS])

    def test_a_gate_mistyped_or_set_in_the_local_file_reads_as_ask(self):
        self.versions("0.2.0", "0.2.0")
        self.write(self.root, SET, '{"gates": "rule only"}\n')
        self.write(self.root, LOCALSET, '{"gates": "rule-only"}\n')
        self.assertEqual(self.note(), [GUARDS_CC])

    def test_a_missing_guard_file_is_named(self):
        self.versions("0.2.0", "0.2.0")
        os.remove(os.path.join(self.root, ".claude", "settings.local.json"))
        self.assertEqual(self.note(), [
            "reverse-ponytail guards: a commit, a push or a write to GitHub rests on the core's rules, as a guard file is missing "
            "(gates: ask); git's commit-msg and pre-push hooks are in place.",
            "reverse-ponytail: .claude/settings.local.json, a guard file, is missing: run reverse-ponytail's setup (/reverse-ponytail:setup).",
            "reverse-ponytail: whether the guard files hold every rule the settings call for is what `reverse-ponytail-guards check` "
            "says; this note does not run it."])

    def test_gits_hooks_missing_or_another_programs_are_named(self):
        self.versions("0.2.0", "0.2.0")
        os.remove(os.path.join(self.root, ".git", "hooks", "pre-push"))
        self.write(self.root, ".git/hooks/commit-msg", "#!/bin/sh\n# another program's hook\nexit 0\n")
        self.assertEqual(self.note(), [
            GATE + "; forbidden commands are refused.",
            "reverse-ponytail: git's commit-msg hook in .git/hooks is another program's: git no longer refuses an attribution line "
            "until it is put back: run reverse-ponytail's setup (/reverse-ponytail:setup).",
            "reverse-ponytail: git's pre-push hook is missing from .git/hooks: git no longer refuses a forced push or an attribution "
            "line in a pushed commit until it is put back: run reverse-ponytail's setup (/reverse-ponytail:setup)."])

    def native(self, path):
        """`path` as this side's git takes it in its config."""
        return path

    def test_an_absolute_hooks_path_is_read(self):
        self.versions("0.2.0", "0.2.0")
        hooks = os.path.join(self.root, "hk")
        for name in ("commit-msg", "pre-push"):
            self.write(self.root, "hk/" + name, GIT_HOOK)
            os.chmod(os.path.join(hooks, name), 0o755)
        subprocess.run(["git", "-C", self.root, "config", "core.hooksPath", self.native(hooks)], check=True, timeout=60)
        self.assertEqual(self.note(), [GUARDS_CC])
        os.remove(os.path.join(hooks, "pre-push"))
        self.assertIn("reverse-ponytail: git's pre-push hook is missing from", "\n".join(self.note()))

    def test_files_with_windows_line_endings_are_read(self):
        self.versions("0.2.0", "0.1.0")
        self.write(self.plugin, "core/CHANGES.md", self.LOG.replace("\n", "\r\n"))
        with open(os.path.join(self.root, COPY), "w", encoding="utf-8", newline="\r\n") as f:
            f.write(self.core("0.1.0", "Old rules.\n"))
        said = self.said()
        self.assertEqual(said[:1], [self.went("0.1.0", "0.2.0")])
        self.assertIn("New in 0.2.0.", [line.rstrip("\r") for line in said])
        self.assertNotIn("The first.", "\n".join(said))

    def test_a_project_not_in_git_makes_no_claim_about_gits_hooks(self):
        self.versions("0.2.0", "0.2.0")
        shutil.rmtree(os.path.join(self.root, ".git"))
        self.assertEqual(self.note(), [GATE + "; forbidden commands are refused."])

    def test_a_one_line_hook_is_another_programs(self):
        self.versions("0.2.0", "0.2.0")
        self.write(self.root, ".git/hooks/commit-msg", "exit 0")
        self.assertEqual(self.note()[1:], [
            "reverse-ponytail: git's commit-msg hook in .git/hooks is another program's: git no longer refuses an attribution line "
            "until it is put back: run reverse-ponytail's setup (/reverse-ponytail:setup)."])

    def test_a_hook_git_cannot_run_is_named(self):
        self.versions("0.2.0", "0.2.0")
        os.chmod(os.path.join(self.root, ".git", "hooks", "pre-push"), 0o644)
        self.assertEqual(self.note()[1:], [
            "reverse-ponytail: git's pre-push hook in .git/hooks is not executable, so git does not run it: git no longer refuses a "
            "forced push or an attribution line in a pushed commit until it is put back: run reverse-ponytail's setup "
            "(/reverse-ponytail:setup)."])

    def test_a_worktree_finds_its_repositorys_hooks(self):
        self.versions("0.2.0", "0.2.0")
        git = ["git", "-C", self.root, "-c", "user.name=t", "-c", "user.email=t@example.com"]
        for args in (["add", "--", ".reverse-ponytail", ".claude", ".codex"], ["commit", "-q", "-m", "x"],
                     ["worktree", "add", "-q", os.path.join(self.root, "..", "tree")]):
            subprocess.run(git + args, check=True, timeout=60, env=clean_env(), capture_output=True)
        self.assertEqual(self.note(cwd=os.path.realpath(os.path.join(self.root, "..", "tree"))), [GUARDS_CC])

    def test_a_session_below_the_top_folder_is_named(self):
        self.versions("0.2.0", "0.2.0")
        os.makedirs(os.path.join(self.root, "sub"))
        self.assertEqual(self.said(cwd=os.path.join(self.root, "sub")), [
            "reverse-ponytail: this session started below the project's top folder, so only .claude/settings.local.json's rules "
            "load in it, not .claude/settings.json's (on Windows neither: start sessions in the top folder)."])

    def test_a_missing_copy_is_named_in_claude_code(self):
        self.versions("0.2.0", "0.2.0")
        os.remove(os.path.join(self.root, COPY))
        self.assertEqual(self.said(), [
            f"reverse-ponytail: {COPY}, the copy of the core, is missing, so this session runs without the core: "
            "run reverse-ponytail's setup (/reverse-ponytail:setup)."])

    @unittest.skipUnless(shutil.which("jq"), "jq is not installed")
    def test_approvals_off_in_codex_are_named(self):
        self.versions("0.2.0", "0.2.0")
        for mode in ("bypassPermissions", "dontAsk"):
            self.assertIn("reverse-ponytail guards: a commit, a push or a write to GitHub is refused by the rules files' prompt "
                          "lines, as approvals are off (gates: ask)" + HOLDS, self.note(codex=True, permission_mode=mode))
            self.assertIn(f"reverse-ponytail: approvals were off at this session's start (permission_mode {mode}): a prompt line "
                          "refuses a commit, a push or a write to GitHub instead of asking, so the owner runs it.",
                          self.note(codex=True, permission_mode=mode))
        self.assertNotIn("approvals were off", self.note(codex=True, permission_mode="default"))
        self.assertIn(GUARDS_CODEX, self.note(codex=True, permission_mode="default"))

    def test_a_long_changelog_is_cut_with_a_pointer(self):
        self.versions("0.2.0", "0.1.0")
        self.write(self.plugin, "core/CHANGES.md", "# Changes\n\n## 0.2.0\n\n" + "A line of change.\n" * 1000 + "\n## 0.1.0\n")
        said = "\n".join(self.said())
        self.assertIn("[cut here: the whole is in .reverse-ponytail/core/CHANGES.md]", said)
        self.assertLess(len(said), 7000)

    def no_jq(self):
        bin_dir = os.path.join(self.tmp.name, "nojq")
        os.makedirs(bin_dir)
        for tool in ("bash", "cat", "cp", "dirname", "git", "grep", "head", "mv", "rm", "sed", "awk", "wc", "tr"):
            os.symlink(shutil.which(tool), os.path.join(bin_dir, tool))
        return bin_dir

    def run_without_jq(self, codex=False):
        bin_dir = self.no_jq()
        return subprocess.run([os.path.join(bin_dir, "bash"), os.path.join(self.plugin, "hooks", "load.sh")], input="{}",
                              capture_output=True, text=True, timeout=60, cwd=self.root, env=dict(self.env(codex), PATH=bin_dir))

    def test_without_jq_codex_is_told_of_a_missing_copy(self):
        self.versions("0.2.0", "0.2.0")
        os.remove(os.path.join(self.root, COPY))
        self.assertIn(f"reverse-ponytail: {COPY}, the copy of the core, is missing, so this session runs without the core: "
                      "run reverse-ponytail's setup ($reverse-ponytail:setup).", self.run_without_jq(codex=True).stdout.splitlines())

    def test_without_jq_only_the_gates_own_words_read_as_rule_only(self):
        self.versions("0.2.0", "0.2.0")
        self.write(self.root, SET, '{"gates": "ask", "why": "rule-only was tried"}\n')
        self.assertEqual(self.run_without_jq().stdout.splitlines(), [GUARDS_CC])

    def test_a_session_folder_reached_by_a_link_is_the_top_folder(self):
        self.versions("0.2.0", "0.2.0")
        link = os.path.join(self.tmp.name, "link")
        os.symlink(self.root, link)
        self.assertEqual(self.note(cwd=link), [GUARDS_CC])

    def test_without_jq_the_gate_is_read_by_its_words(self):
        self.versions("0.2.0", "0.2.0")
        self.write(self.root, SET, '{"gates": "rule-only"}\n')
        bin_dir = self.no_jq()
        r = subprocess.run([os.path.join(bin_dir, "bash"), os.path.join(self.plugin, "hooks", "load.sh")], input="{}",
                           capture_output=True, text=True, timeout=60, cwd=self.root, env=dict(self.env(False), PATH=bin_dir))
        self.assertEqual(r.stdout.splitlines(), ["reverse-ponytail guards: a commit, a push or a write to GitHub rests on the "
                                                 "core's rules (gates: rule-only)" + HOLDS], r.stderr)


@unittest.skipUnless(windows_temp(), "Windows PowerShell is not reachable from here")
class ReplacePowerShell(Replace):
    """Each case of Replace, on the PowerShell side."""

    def temp_dir(self):
        return windows_temp()

    def win(self, path):
        return subprocess.run(["wslpath", "-w", path], capture_output=True, text=True, timeout=60).stdout.strip()

    def env(self, codex):
        env = dict(clean_env(), CLAUDE_PLUGIN_ROOT=self.win(self.plugin), WSLENV="PLUGIN_ROOT:CLAUDE_PLUGIN_ROOT")
        if codex:
            env["PLUGIN_ROOT"] = self.win(self.plugin)
        return env

    def run_hook(self, codex=False, cwd=None, **extra):
        return subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                               self.win(os.path.join(self.plugin, "hooks", "load.ps1"))],
                              input=json.dumps(dict(cwd=self.win(cwd or self.root), **extra)), capture_output=True,
                              text=True, encoding="utf-8", timeout=120, env=self.env(codex), cwd=ROOT)

    def attrib(self, path, on):
        subprocess.run(["powershell.exe", "-NoProfile", "-Command",
                        f"(Get-Item -LiteralPath '{self.win(path)}').IsReadOnly = ${'true' if on else 'false'}"],
                       capture_output=True, timeout=60, check=True)

    def block(self, path):
        """Make `path` read-only, so moving the new file over it fails."""
        self.blocked = os.path.join(self.root, path)
        self.attrib(self.blocked, True)

    def unblock(self):
        if getattr(self, "blocked", None):
            self.attrib(self.blocked, False)
            self.blocked = None

    def test_without_jq_the_copy_is_still_replaced(self):
        self.skipTest("jq is the bash side's")

    def test_without_jq_the_gate_is_read_by_its_words(self):
        self.skipTest("jq is the bash side's")

    def test_without_jq_codex_is_told_of_a_missing_copy(self):
        self.skipTest("jq is the bash side's")

    def test_without_jq_only_the_gates_own_words_read_as_rule_only(self):
        self.skipTest("jq is the bash side's")

    def test_a_session_folder_reached_by_a_link_is_the_top_folder(self):
        self.skipTest("a WSL link is no folder to Windows")

    def test_a_worktree_finds_its_repositorys_hooks(self):
        self.skipTest("a worktree WSL's git makes is no repository to Windows' git; test_an_absolute_hooks_path_is_read "
                      "reads the same code")

    def native(self, path):
        return self.win(path).replace("\\", "/")

    def test_a_hook_git_cannot_run_is_named(self):
        self.skipTest("git for Windows runs a hook whatever its mode")


# #17: the same cases run against load.py, started by the launcher as hooks.json will start it: run.sh
# under this machine's Linux Python, run.ps1 under the Windows Python it finds. Each pair must hand the
# same text until load.sh and load.ps1 are deleted. load.py reads no jq, so its jq-less cases are rewritten.
LIB = os.path.join(ROOT, "plugin", "lib")


class BashPython(Bash):
    """Each case of Bash, against load.py through run.sh."""

    def run_hook(self, cwd=None, plugin_root="/plugin", claude_plugin_root=None, here=ROOT, stdin=None):
        env = clean_env()
        if plugin_root:
            env["PLUGIN_ROOT"] = plugin_root
        if plugin_root or claude_plugin_root:
            env["CLAUDE_PLUGIN_ROOT"] = claude_plugin_root or plugin_root
        return subprocess.run(["sh", os.path.join(HOOKS, "run.sh"), "load"],
                              input=self.stdin(cwd or self.root) if stdin is None else stdin,
                              capture_output=True, text=True, timeout=60, env=env, cwd=here)

    def raw_command(self):
        return ["sh", os.path.join(HOOKS, "run.sh"), "load"]

    def test_without_jq_codex_is_handed_its_files(self):
        tools = os.path.join(self.tmp.name, "nojq")
        os.makedirs(tools)
        for tool in ("sh", "python3", "git", "readlink"):
            os.symlink(shutil.which(tool), os.path.join(tools, tool))
        env = dict(clean_env(), PLUGIN_ROOT="/plugin", CLAUDE_PLUGIN_ROOT="/plugin", PATH=tools)
        r = subprocess.run([os.path.join(tools, "sh"), os.path.join(HOOKS, "run.sh"), "load"], input=self.stdin(self.root),
                           capture_output=True, text=True, timeout=60, env=env, cwd=ROOT)
        self.assertEqual(json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"], text(
            COPY, ADAPTERS + "testrun-command.md", ADAPTERS + "plandoc-chatgpt-pages.md", LOCAL, SET, LOCALSET))

    def where(self, path):
        return path

    def test_it_writes_lf_line_ends(self):
        env = dict(clean_env(), PLUGIN_ROOT="/plugin", CLAUDE_PLUGIN_ROOT="/plugin", WSLENV="PLUGIN_ROOT:CLAUDE_PLUGIN_ROOT")
        r = subprocess.run(self.raw_command(), input=self.stdin(self.where(self.root)).encode("utf-8"), capture_output=True,
                           timeout=120, env=env, cwd=ROOT)
        self.assertTrue(r.stdout, r.stderr)
        self.assertNotIn(b"\r\n", r.stdout)


@unittest.skipUnless(windows_temp(), "Windows PowerShell is not reachable from here")
class PowerShellPython(PowerShell):
    """Each case of PowerShell, against load.py through run.ps1, under a Windows Python."""

    def run_hook(self, cwd=None, plugin_root="/plugin", claude_plugin_root=None, here=ROOT, stdin=None):
        env = dict(clean_env(), WSLENV="PLUGIN_ROOT:CLAUDE_PLUGIN_ROOT")
        if plugin_root:
            env["PLUGIN_ROOT"] = plugin_root
        if plugin_root or claude_plugin_root:
            env["CLAUDE_PLUGIN_ROOT"] = claude_plugin_root or plugin_root
        return subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                               self.win(os.path.join(HOOKS, "run.ps1")), "load"],
                              input=self.stdin(self.win(cwd or self.root)) if stdin is None else stdin,
                              capture_output=True, text=True, encoding="utf-8", timeout=120, env=env, cwd=here)

    def raw_command(self):
        return ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                self.win(os.path.join(HOOKS, "run.ps1")), "load"]

    def where(self, path):
        return self.win(path)

    def test_it_writes_lf_line_ends(self):
        env = dict(clean_env(), PLUGIN_ROOT="/plugin", CLAUDE_PLUGIN_ROOT="/plugin", WSLENV="PLUGIN_ROOT:CLAUDE_PLUGIN_ROOT")
        r = subprocess.run(self.raw_command(), input=self.stdin(self.where(self.root)).encode("utf-8"), capture_output=True,
                           timeout=120, env=env, cwd=ROOT)
        self.assertTrue(r.stdout, r.stderr)
        self.assertNotIn(b"\r\n", r.stdout)


def launcher_plugin(case):
    """The throwaway plugin folder of a Replace case, given the launchers and load.py."""
    for name in ("run.sh", "run.ps1"):
        shutil.copy(os.path.join(HOOKS, name), os.path.join(case.plugin, "hooks", name))
    os.makedirs(os.path.join(case.plugin, "lib"))
    shutil.copy(os.path.join(LIB, "load.py"), os.path.join(case.plugin, "lib", "load.py"))


class JsonRead:
    """Replace's jq-less cases, rewritten for load.py, which reads the settings as JSON and hands Codex its
    files on every machine (#17)."""

    def test_without_jq_the_copy_is_still_replaced(self):
        self.skipTest("retired with jq: load.py has no jq-less path")

    def test_without_jq_codex_is_told_of_a_missing_copy(self):
        self.versions("0.2.0", "0.2.0")
        os.remove(os.path.join(self.root, COPY))
        self.assertIn(f"reverse-ponytail: {COPY}, the copy of the core, is missing: run reverse-ponytail's setup "
                      "($reverse-ponytail:setup).", self.note(codex=True))

    def test_without_jq_only_the_gates_own_words_read_as_rule_only(self):
        self.versions("0.2.0", "0.2.0")
        self.write(self.root, SET, '{"gates": "ask", "why": "rule-only was tried"}\n')
        self.assertEqual(self.note(), [GUARDS_CC])

    def test_without_jq_the_gate_is_read_by_its_words(self):
        self.versions("0.2.0", "0.2.0")
        self.write(self.root, SET, '{"gates": "rule-only"}\n')
        self.assertEqual(self.note(), ["reverse-ponytail guards: a commit, a push or a write to GitHub rests on the "
                                       "core's rules (gates: rule-only)" + HOLDS])


class ReplacePython(JsonRead, Replace):
    """Each case of Replace, against load.py through run.sh."""

    def setUp(self):
        super().setUp()
        launcher_plugin(self)

    def run_hook(self, codex=False, cwd=None, **extra):
        return subprocess.run(["sh", os.path.join(self.plugin, "hooks", "run.sh"), "load"],
                              input=json.dumps(dict(cwd=cwd or self.root, **extra)), capture_output=True, text=True,
                              timeout=60, env=self.env(codex))


@unittest.skipUnless(windows_temp(), "Windows PowerShell is not reachable from here")
class ReplacePowerShellPython(JsonRead, ReplacePowerShell):
    """Each case of ReplacePowerShell, against load.py through run.ps1, under a Windows Python."""

    def setUp(self):
        super().setUp()
        launcher_plugin(self)

    def run_hook(self, codex=False, cwd=None, **extra):
        return subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                               self.win(os.path.join(self.plugin, "hooks", "run.ps1")), "load"],
                              input=json.dumps(dict(cwd=self.win(cwd or self.root), **extra)), capture_output=True,
                              text=True, encoding="utf-8", timeout=120, env=self.env(codex), cwd=ROOT)


class Bash_NoJq(unittest.TestCase):
    def test_without_jq_codex_is_handed_the_note_and_told_why_no_core(self):
        env = dict(clean_env(), PLUGIN_ROOT="/plugin", CLAUDE_PLUGIN_ROOT="/plugin", PATH="/nonexistent")
        r = subprocess.run([shutil.which("bash") or "/bin/bash", os.path.join(HOOKS, "load.sh")], input="{}", capture_output=True,
                           text=True, timeout=60, env=env, cwd=ROOT)
        lines = r.stdout.splitlines()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(lines and lines[0].startswith("reverse-ponytail guards: "), lines)
        self.assertIn("reverse-ponytail: jq was not found, so the core was not handed: read the files AGENTS.md names.", lines)


class LoadEdges(ReplacePython):
    """#17's build review: cases of load.py no check held, each a rule the old hooks kept as well."""

    def handed_codex(self):
        return self.note(codex=True)

    def test_an_adapter_name_holding_a_path_or_a_newline_is_not_read(self):
        self.versions("0.2.0", "0.2.0")
        for name in ("command/../../x", "command\n"):
            with self.subTest(name=name):
                self.write(self.root, SET, json.dumps({"adapters": {"testrun": {"name": name}}}) + "\n")
                got = self.handed_codex()
                self.assertNotIn("testrun adapter", got)
                self.assertNotIn("=====" + " .reverse-ponytail/core/adapters/testrun", got)

    def test_in_claude_code_approvals_off_are_not_named(self):
        self.versions("0.2.0", "0.2.0")
        self.assertEqual(self.note(permission_mode="bypassPermissions"), [GUARDS_CC])

    def test_a_marker_that_only_starts_like_ours_is_another_programs(self):
        self.versions("0.2.0", "0.2.0")
        self.write(self.root, ".git/hooks/commit-msg", "#!/bin/sh\n# reverse-ponytail git hooks of another kind\nexit 0\n")
        self.assertIn("git's commit-msg hook in .git/hooks is another program's", "\n".join(self.note()))

    def test_a_marker_with_no_version_and_crlf_is_ours(self):
        self.versions("0.2.0", "0.2.0")
        for name in ("commit-msg", "pre-push"):
            self.write(self.root, ".git/hooks/" + name, "#!/bin/sh\r\n# reverse-ponytail git hook\r\nexit 0\r\n")
        self.assertEqual(self.note(), [GUARDS_CC])

    def test_the_gate_is_read_in_its_own_case(self):
        self.versions("0.2.0", "0.2.0")
        self.write(self.root, SET, '{"gates": "Rule-Only"}\n')
        self.assertEqual(self.note(), [GUARDS_CC])

    def test_in_claude_code_the_gaps_come_before_what_the_replacement_says(self):
        self.versions("0.2.0", "0.1.0")
        os.remove(os.path.join(self.root, ".claude/settings.json"))
        lines = self.note()
        gap = next(i for i, l in enumerate(lines) if "a guard file, is missing" in l)
        went = lines.index(self.went("0.1.0", "0.2.0"))
        self.assertLess(gap, went)

    def test_a_changelog_with_crlf_is_said_without_its_crs(self):
        self.versions("0.2.0", "0.1.0")
        self.write(self.plugin, "core/CHANGES.md", self.LOG.replace("\n", "\r\n"))
        # Read as bytes: text mode would turn each CR into a line end.
        r = subprocess.run(["sh", os.path.join(self.plugin, "hooks", "run.sh"), "load"],
                           input=json.dumps({"cwd": self.root}).encode("utf-8"), capture_output=True, timeout=60,
                           env=self.env(False))
        self.assertIn(b"New in 0.2.0.", r.stdout)
        self.assertNotIn(b"\r", r.stdout)

    def test_a_write_that_fails_leaves_no_temporary_file(self):
        self.versions("0.2.0", "0.1.0")
        os.remove(os.path.join(self.root, self.CHANGES))
        os.makedirs(os.path.join(self.root, self.CHANGES, "in-the-way"))
        self.assertIn(f"{self.CHANGES} could not be written", "\n".join(self.said()))
        left = [n for _, _, names in os.walk(os.path.join(self.root, ".reverse-ponytail")) for n in names if n.endswith(".tmp")]
        self.assertEqual(left, [])

    def test_a_file_that_cannot_be_read_is_handed_empty(self):
        self.versions("0.2.0", "0.2.0")
        path = os.path.join(self.root, LOCAL)
        os.chmod(path, 0)
        try:
            if os.access(path, os.R_OK):
                self.skipTest("this user reads every file")
            got = self.handed_codex()
        finally:
            os.chmod(path, 0o644)
        self.assertIn(f"===== {LOCAL} =====\n\n", got)
        self.assertNotIn("None", got)

    def test_odd_input_fails_open_with_one_line(self):
        self.versions("0.2.0", "0.2.0")
        r = self.run_hook(cwd="a\u0000b")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("reverse-ponytail: the loading hook failed", r.stdout)


class Entry(unittest.TestCase):
    """The plugin's hooks.json: one SessionStart entry, each side's command starting the launcher (#17)."""

    def test_the_entry(self):
        with open(os.path.join(HOOKS, "hooks.json"), encoding="utf-8") as f:
            hooks = json.load(f)["hooks"]
        self.assertEqual(list(hooks), ["SessionStart"])
        [group] = hooks["SessionStart"]
        self.assertEqual(group["matcher"], "^(startup|clear|compact)$")
        [entry] = group["hooks"]
        self.assertEqual(entry["additionalContextLimit"], 0)
        self.assertEqual(entry["timeout"], 30)
        self.assertEqual(entry["command"], 'sh "${CLAUDE_PLUGIN_ROOT}/hooks/run.sh" load')
        self.assertEqual(entry["commandWindows"],
                         'powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/hooks/run.ps1" load')


class ThisRepository(unittest.TestCase):
    def run_hook(self):
        return subprocess.run(["bash", os.path.join(HOOKS, "load.sh")], input=json.dumps({"cwd": ROOT}),
                              capture_output=True, text=True, timeout=60,
                              env=dict(clean_env(), PLUGIN_ROOT="/plugin", CLAUDE_PLUGIN_ROOT="/plugin"))

    def test_it_hands_the_root_core_and_the_local_workflow(self):
        r = self.run_hook()
        got = json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]
        heads = [line for line in got.splitlines() if line.startswith("===== ")]
        settings = [f"===== {p} =====" for p in (SET, LOCALSET) if os.path.exists(os.path.join(ROOT, p))]
        self.assertEqual(heads, ["===== WORKFLOW.md =====", f"===== {LOCAL} ====="] + settings)
        with open(os.path.join(ROOT, "WORKFLOW.md"), encoding="utf-8") as f:
            self.assertIn(f.read(), got)


@unittest.skipUnless(windows_temp(), "Windows PowerShell is not reachable from here")
class ThisRepositoryPowerShell(ThisRepository):
    def run_hook(self):
        win = lambda p: subprocess.run(["wslpath", "-w", p], capture_output=True, text=True, timeout=60).stdout.strip()
        env = dict(clean_env(), PLUGIN_ROOT="/plugin", CLAUDE_PLUGIN_ROOT="/plugin", WSLENV="PLUGIN_ROOT:CLAUDE_PLUGIN_ROOT")
        return subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                               win(os.path.join(HOOKS, "load.ps1"))], input=json.dumps({"cwd": win(ROOT)}),
                              capture_output=True, text=True, encoding="utf-8", timeout=120, env=env, cwd=ROOT)



if __name__ == "__main__":
    unittest.main()
