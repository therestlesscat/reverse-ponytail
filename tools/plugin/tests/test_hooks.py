"""24e: the loading hook, given a project (#24, part 6); #26: the copy's replacement (part 1) and the
note on which guards hold (part 2); #17: the hook in Python, lib/load.py, started by the launcher.

Each case runs on both systems: through run.sh under this machine's Python, and through run.ps1 under
the Windows Python it finds where `powershell.exe` and `wslpath` are (WSL on Windows), its projects in
the Windows temporary folder so Windows' git reads them. Both must hand the same text."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
HOOKS = os.path.join(ROOT, "plugin", "hooks")
LIB = os.path.join(ROOT, "plugin", "lib")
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
    # Its `Core:` line names the plugin's core, so the update check (#5) has nothing to say here.
    LOCAL: f"# Local workflow\n\nCore: {CORE_LINE.split()[3]}, the copy beside this file.\n\nThe code word is HERON-4.\n",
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
# What the note says of the command guard (#29) where settings.json is found: off Windows, a part of its one
# line by the gate; on Windows, a gap line.
GUARD_ASK = "; the command guard refuses forbidden commands in any form, and gated ones in a form the rules cannot see"
GUARD_RULE_ONLY = "; the command guard refuses forbidden commands in any form"
GUARD_OFF = "the command guard is off on Windows until #28."


def with_guard(line, part):
    """The note's one line with the command guard's part before its full stop."""
    return line[:-1] + part + "."


def clean_env():
    return {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "PLUGIN_", "CLAUDE"))}


def text(*paths, notes=(), files=FILES, guard=""):
    """The text the hook hands: its heading, each note, then each file under its heading line."""
    out = HEAD + f"\n{with_guard(GUARDS_CODEX, guard)}\n" + "".join(f"\nreverse-ponytail: {n}\n" for n in notes)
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

    windows = False

    def text(self, *paths, notes=(), files=FILES):
        """The text the hook hands here: settings.json is in every project of these cases, so the note names
        the command guard, or on Windows says it is off."""
        if self.windows:
            return text(*paths, notes=[GUARD_OFF] + list(notes), files=files)
        return text(*paths, notes=notes, files=files, guard=GUARD_ASK)

    def cc_note(self):
        """The note Claude Code is given in these cases' project, where settings.json says `gates: ask`."""
        return [GUARDS_CC, "reverse-ponytail: " + GUARD_OFF] if self.windows else [with_guard(GUARDS_CC, GUARD_ASK)]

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
        return subprocess.run(["sh", os.path.join(HOOKS, "run.sh"), "load"],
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
                         self.text(COPY, ADAPTERS + "testrun-command.md",
                              ADAPTERS + "plandoc-chatgpt-pages.md", LOCAL, SET, LOCALSET))

    def test_a_missing_copy_is_named_and_the_rest_handed(self):
        self.drop(COPY)
        self.assertEqual(self.handed(), self.text(
            ADAPTERS + "testrun-command.md", ADAPTERS + "plandoc-chatgpt-pages.md",
            LOCAL, SET, LOCALSET, notes=[f"{COPY}, the copy of the core, is missing: {SETUP}."]))

    def test_settings_that_are_not_json_are_named_and_the_core_still_handed(self):
        self.put(LOCALSET, '{"adapters": ')
        self.assertEqual(self.handed(), self.text(
            COPY, LOCAL, notes=[f"{LOCALSET} is not a JSON object, so the settings were not read: {self.check}."]))

    def test_a_broken_committed_file_beside_a_good_local_one_hands_neither(self):
        self.put(SET, '{"adapters": ')
        self.assertEqual(self.handed(), self.text(
            COPY, LOCAL, notes=[f"{SET} is not a JSON object, so the settings were not read: {self.check}."]))

    def test_a_missing_adapter_and_local_workflow_are_named(self):
        self.drop(ADAPTERS + "testrun-command.md")
        self.drop(LOCAL)
        self.assertEqual(self.handed(), self.text(
            COPY, ADAPTERS + "plandoc-chatgpt-pages.md", SET, LOCALSET, notes=[
                f"{ADAPTERS}testrun-command.md, the testrun adapter the settings choose, is missing: {SETUP}.",
                f"{LOCAL}, the local workflow, is missing: {SETUP}."]))

    def test_the_local_settings_choose_over_the_committed_ones(self):
        self.put(LOCALSET, '{"adapters": {"plandoc": {"codex": {"name": "claude-docs"}}}}\n')
        files = dict(FILES, **{LOCALSET: '{"adapters": {"plandoc": {"codex": {"name": "claude-docs"}}}}\n'})
        self.assertEqual(self.handed(), self.text(
            COPY, ADAPTERS + "testrun-command.md", ADAPTERS + "plandoc-claude-docs.md",
            LOCAL, SET, LOCALSET, files=files))

    def test_an_adapter_name_that_is_a_path_is_not_read(self):
        self.put(SET, json.dumps({"adapters": {"testrun": {"name": "../../WORKFLOW"}}}))
        files = dict(FILES, **{SET: json.dumps({"adapters": {"testrun": {"name": "../../WORKFLOW"}}})})
        self.assertEqual(self.handed(), self.text(COPY, LOCAL, SET, LOCALSET, files=files))

    def test_no_settings_files_hand_no_adapter(self):
        self.drop(SET)
        self.drop(LOCALSET)
        # With no settings.json the command guard does not act, and the note does not name it.
        self.assertEqual(self.handed(), text(COPY, LOCAL))

    def test_a_byte_order_mark_is_not_handed(self):
        self.put(LOCAL, b"\xef\xbb\xbf" + FILES[LOCAL].encode(), raw=True)
        self.put(SET, b"\xef\xbb\xbf" + FILES[SET].encode(), raw=True)
        self.assertEqual(self.handed(), self.text(
            COPY, ADAPTERS + "testrun-command.md",
            ADAPTERS + "plandoc-chatgpt-pages.md", LOCAL, SET, LOCALSET))

    def test_text_that_is_not_ascii_is_handed_as_it_is(self):
        files = dict(FILES, **{LOCAL: FILES[LOCAL].replace("HERON-4", "HÉRON-4 — été")})
        self.put(LOCAL, files[LOCAL])
        self.assertEqual(self.handed(), self.text(
            COPY, ADAPTERS + "testrun-command.md",
            ADAPTERS + "plandoc-chatgpt-pages.md", LOCAL, SET, LOCALSET, files=files))

    def test_without_plugin_root_it_hands_only_the_note_as_in_claude_code(self):
        r = self.run_hook(plugin_root=None, claude_plugin_root="/plugin")
        self.assertEqual((r.returncode, r.stdout.splitlines()), (0, self.cc_note()), r.stderr)

    def test_a_plugin_root_that_is_not_this_plugins_hands_only_the_note(self):
        r = self.run_hook(plugin_root="/elsewhere", claude_plugin_root="/plugin")
        self.assertEqual((r.returncode, r.stdout.splitlines()), (0, self.cc_note()), r.stderr)

    def same_folder_two_ways(self):
        sub = os.path.join(self.root, "sub")
        return sub, sub + "/."

    def test_the_plugins_folder_spelled_two_ways_still_hands_the_project(self):
        plugin_root, claude_plugin_root = self.same_folder_two_ways()
        self.assertEqual(self.handed(plugin_root=plugin_root, claude_plugin_root=claude_plugin_root), self.text(
            COPY, ADAPTERS + "testrun-command.md", ADAPTERS + "plandoc-chatgpt-pages.md", LOCAL, SET, LOCALSET))

    def test_settings_that_are_empty_null_or_a_list_are_not_read(self):
        for body in ("", "null", "[]"):
            self.put(LOCALSET, body)
            self.assertEqual(self.handed(), self.text(COPY, LOCAL, notes=[
                f"{LOCALSET} is not a JSON object, so the settings were not read: {self.check}."]), body)

    def test_a_local_entry_that_is_not_an_object_takes_the_adapter_away(self):
        body = '{"adapters": {"plandoc": {"codex": {"name": 5}}, "testrun": "command"}}\n'
        self.put(LOCALSET, body)
        self.assertEqual(self.handed(), self.text(COPY, LOCAL, SET, LOCALSET, files=dict(FILES, **{LOCALSET: body})))

    def test_keys_are_matched_with_their_case(self):
        body = json.dumps({"adapters": {"Plandoc": {"codex": {"name": "chatgpt-pages"}}, "testrun": {"Name": "command"}}})
        self.put(SET, body)
        self.assertEqual(self.handed(), self.text(COPY, LOCAL, SET, LOCALSET, files=dict(FILES, **{SET: body})))

    def test_input_with_no_cwd_reads_the_hooks_own_folder(self):
        r = self.run_hook(here=os.path.join(self.root, "sub"), stdin="{}")
        self.assertEqual(json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"], self.text(
            COPY, ADAPTERS + "testrun-command.md",
            ADAPTERS + "plandoc-chatgpt-pages.md", LOCAL, SET, LOCALSET))

    def test_a_folder_that_is_no_project_is_handed_nothing(self):
        shutil.rmtree(os.path.join(self.root, ".reverse-ponytail"))
        self.assertIsNone(self.handed())

    def test_the_cores_own_repository_hands_its_root_core_and_no_adapter(self):
        core = "<!-- reverse-ponytail core 0.1.0 -->\n\n" + FILES[COPY]
        self.put("WORKFLOW.md", core)
        self.drop(COPY)
        self.assertEqual(self.handed(), self.text("WORKFLOW.md", LOCAL, SET, LOCALSET, files=dict(FILES, **{"WORKFLOW.md": core})))

    def test_a_copy_wins_over_a_root_core(self):
        self.put("WORKFLOW.md", "<!-- reverse-ponytail core 0.1.0 -->\n\nThe root.\n")
        self.assertEqual(self.handed(), self.text(
            COPY, ADAPTERS + "testrun-command.md",
            ADAPTERS + "plandoc-chatgpt-pages.md", LOCAL, SET, LOCALSET))

    def test_a_root_workflow_with_no_version_line_is_no_core(self):
        self.put("WORKFLOW.md", "# The project's own\n")
        self.drop(COPY)
        got = self.handed() or ""
        self.assertNotIn("The project's own", got)
        self.assertIn(f"{COPY}, the copy of the core, is missing", got)

    def raw_command(self):
        return ["sh", os.path.join(HOOKS, "run.sh"), "load"]

    def test_without_jq_codex_is_handed_its_files(self):
        if type(self) is not Bash:
            self.skipTest("the Linux side's")
        tools = os.path.join(self.tmp.name, "nojq")
        os.makedirs(tools)
        for tool in ("sh", "python3", "git", "readlink"):
            os.symlink(shutil.which(tool), os.path.join(tools, tool))
        env = dict(clean_env(), PLUGIN_ROOT="/plugin", CLAUDE_PLUGIN_ROOT="/plugin", PATH=tools)
        r = subprocess.run([os.path.join(tools, "sh"), os.path.join(HOOKS, "run.sh"), "load"], input=self.stdin(self.root),
                           capture_output=True, text=True, timeout=60, env=env, cwd=ROOT)
        self.assertEqual(json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"], self.text(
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
class PowerShell(Bash):
    """Each case, on Windows: load.py through run.ps1, under the Windows Python it finds, in Windows PowerShell 5.1."""

    windows = True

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
                               self.win(os.path.join(HOOKS, "run.ps1")), "load"],
                              input=self.stdin(self.win(cwd or self.root)) if stdin is None else stdin,
                              capture_output=True, text=True, encoding="utf-8", timeout=120, env=env, cwd=here)

    def raw_command(self):
        return ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                self.win(os.path.join(HOOKS, "run.ps1")), "load"]

    def where(self, path):
        return self.win(path)



class Replace(unittest.TestCase):
    """#26, part 1: a newer core replaces the copy, in both agents, on the bash side. Each case runs a
    copy of the hook from a throwaway plugin folder whose core carries the version the case needs."""

    CHANGES = ".reverse-ponytail/core/CHANGES.md"
    BACKGROUNDS = ".reverse-ponytail/core/WORKFLOW-BACKGROUND.md"
    LOG = "# Changes\n\n## 0.2.0\n\nNew in 0.2.0.\n\n## 0.1.0\n\nThe first.\n"
    RUN, DOC, GONE = (ADAPTERS + n for n in ("testrun-command.md", "plandoc-claude-docs.md", "gone.md"))

    windows = False

    def temp_dir(self):
        return None

    def guarded(self, line, part):
        """The note where settings.json is found: the command guard's part in its one line, or on Windows a
        gap line saying it is off (#29)."""
        return [line, "reverse-ponytail: " + GUARD_OFF] if self.windows else [with_guard(line, part)]

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=self.temp_dir())
        base = os.path.realpath(self.tmp.name)
        self.root, self.plugin = os.path.join(base, "project"), os.path.join(base, "plugin")
        os.makedirs(os.path.join(self.plugin, "hooks"))
        for name in ("run.sh", "run.ps1"):
            shutil.copy(os.path.join(HOOKS, name), os.path.join(self.plugin, "hooks", name))
        os.makedirs(os.path.join(self.plugin, "lib"))
        shutil.copy(os.path.join(LIB, "load.py"), os.path.join(self.plugin, "lib", "load.py"))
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
        ending = max((v for v in (carry, have) if v), key=lambda v: [int(n) for n in v.split(".")])
        for path, body in (("core/WORKFLOW.md", self.core(carry, "New rules.\n")), ("core/CHANGES.md", self.LOG),
                           ("core/WORKFLOW-BACKGROUND.md", "New backgrounds.\n"),
                           ("adapters/testrun-command.md", "New run.\n"), ("adapters/plandoc-claude-docs.md", "New doc.\n"),
                           ("adapters/plandoc-markdown.md", "New markdown.\n")):
            self.write(self.plugin, path, body)
        for path, body in ((COPY, self.core(have, "Old rules.\n")), (self.CHANGES, "Old changes.\n"),
                           (self.BACKGROUNDS, "Old backgrounds.\n"), (self.RUN, "Old run.\n"),
                           (self.DOC, "Old doc.\n"), (self.GONE, "Gone.\n"),
                           # the `Core:` line names the core the case ends with, the newer of the two, so the
                           # update check (#5) is quiet
                           (LOCAL, f"# Local workflow\n\nCore: {ending}, the copy.\n")):
            self.write(self.root, path, body)
        for path, body in GUARD_FILES.items():
            self.write(self.root, path, body)
        for name in ("commit-msg", "pre-push"):
            self.write(self.root, ".git/hooks/" + name, GIT_HOOK)
            os.chmod(os.path.join(self.root, ".git", "hooks", name), 0o755)

    def old(self):
        return {COPY: self.read(COPY), self.CHANGES: "Old changes.\n", self.BACKGROUNDS: "Old backgrounds.\n",
                self.RUN: "Old run.\n", self.DOC: "Old doc.\n",
                self.GONE: "Gone.\n", ADAPTERS + "plandoc-markdown.md": None}

    def project(self):
        return {p: self.read(p) for p in self.old()}

    def env(self, codex):
        env = dict(clean_env(), CLAUDE_PLUGIN_ROOT=self.plugin)
        if codex:
            env["PLUGIN_ROOT"] = self.plugin
        return env

    def run_hook(self, codex=False, cwd=None, **extra):
        return subprocess.run(["sh", os.path.join(self.plugin, "hooks", "run.sh"), "load"],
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
                                          self.BACKGROUNDS: "New backgrounds.\n", self.RUN: "New run.\n", self.DOC: "New doc.\n", self.GONE: "Gone.\n",
                                          ADAPTERS + "plandoc-markdown.md": None})
        left = [n for _, _, names in os.walk(os.path.join(self.root, ".reverse-ponytail")) for n in names if n.endswith(".tmp")]
        self.assertEqual(left, [])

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

    def test_a_copy_without_backgrounds_gains_them(self):
        # #27: a copy made before the backgrounds had a file of their own gets it with the new core.
        self.versions("0.2.0", "0.1.0")
        os.remove(os.path.join(self.root, self.BACKGROUNDS))
        self.assertEqual(self.said()[0], self.went("0.1.0", "0.2.0"))
        self.assertEqual(self.read(self.BACKGROUNDS), "New backgrounds.\n")

    def test_stopped_after_the_backgrounds_the_old_version_stays_and_the_next_start_finishes(self):
        self.versions("0.2.0", "0.1.0")
        self.block(self.DOC)
        self.assertEqual(self.said()[0], f"reverse-ponytail: the copy of the core was not replaced from 0.1.0 to 0.2.0: "
                                         f"{self.DOC} could not be written. It is tried again at the next session start.")
        self.assertEqual((self.read(self.BACKGROUNDS), self.read(COPY)),
                         ("New backgrounds.\n", self.core("0.1.0", "Old rules.\n")))
        self.unblock()
        self.assertEqual(self.said()[0], self.went("0.1.0", "0.2.0"))
        self.assertEqual(self.read(COPY), self.core("0.2.0", "New rules.\n"))

    def test_the_cores_own_repository_replaces_nothing(self):
        self.versions("0.2.0", "0.1.0")
        os.remove(os.path.join(self.root, COPY))
        self.write(self.root, "WORKFLOW.md", self.core("0.1.0", "The root.\n"))
        self.assertEqual(self.said(), [])
        self.assertEqual(self.read("WORKFLOW.md"), self.core("0.1.0", "The root.\n"))

    # The note (#26, part 2).

    def test_the_note_is_one_line_when_every_guard_holds(self):
        self.versions("0.2.0", "0.2.0")
        self.assertEqual(self.note(), [GUARDS_CC])

    # The command guard in the note (#29, Part 4).

    def test_the_command_guard_is_named_where_settings_json_is_found(self):
        self.versions("0.2.0", "0.2.0")
        self.write(self.root, SET, '{"gates": "ask"}\n')
        self.assertEqual(self.note(), self.guarded(GUARDS_CC, GUARD_ASK))
        handed = self.note(codex=True)
        if self.windows:
            self.assertTrue(handed.startswith(HEAD + f"\n{GUARDS_CODEX}\n\nreverse-ponytail: {GUARD_OFF}\n"), handed[:600])
        else:
            self.assertTrue(handed.startswith(HEAD + f"\n{with_guard(GUARDS_CODEX, GUARD_ASK)}\n"), handed[:600])

    def test_the_command_guard_under_rule_only(self):
        self.versions("0.2.0", "0.2.0")
        self.write(self.root, SET, '{"gates": "rule-only"}\n')
        line = "\n".join(self.note())
        self.assertIn(GUARD_OFF if self.windows else GUARD_RULE_ONLY + ".", line)
        self.assertNotIn("and gated ones", line)

    def test_settings_json_that_fails_to_read_still_names_the_guard_by_ask(self):
        # The guard reads such settings as `ask`, as guards.py does, and acts.
        self.versions("0.2.0", "0.2.0")
        self.write(self.root, SET, '{"gates": "rule-only",\n')
        self.assertEqual(self.note(), self.guarded(GUARDS_CC, GUARD_ASK))

    def test_without_settings_json_the_command_guard_is_not_named(self):
        self.versions("0.2.0", "0.2.0")
        self.write(self.root, LOCALSET, '{"gates": "ask"}\n')
        note = "\n".join(self.note())
        self.assertNotIn("command guard", note)

    def test_in_codex_the_note_comes_first_and_names_the_reviewer_agent(self):
        self.versions("0.2.0", "0.2.0")
        self.assertTrue(self.note(codex=True).startswith(HEAD + f"\n{GUARDS_CODEX}\n"))

    def test_rule_only_is_read_from_settings_json(self):
        self.versions("0.2.0", "0.2.0")
        self.write(self.root, SET, '{"gates": "rule-only"}\n')
        self.assertEqual(self.note(), self.guarded("reverse-ponytail guards: a commit, a push or a write to GitHub rests "
                                                   "on the core's rules (gates: rule-only)" + HOLDS, GUARD_RULE_ONLY))

    def test_a_gate_mistyped_or_set_in_the_local_file_reads_as_ask(self):
        self.versions("0.2.0", "0.2.0")
        self.write(self.root, SET, '{"gates": "rule only"}\n')
        self.write(self.root, LOCALSET, '{"gates": "rule-only"}\n')
        self.assertEqual(self.note(), self.guarded(GUARDS_CC, GUARD_ASK))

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

    def test_codex_is_told_of_a_missing_copy(self):
        self.versions("0.2.0", "0.2.0")
        os.remove(os.path.join(self.root, COPY))
        self.assertIn(f"reverse-ponytail: {COPY}, the copy of the core, is missing: run reverse-ponytail's setup "
                      "($reverse-ponytail:setup).", self.note(codex=True))

    def test_only_the_gates_own_words_read_as_rule_only(self):
        self.versions("0.2.0", "0.2.0")
        self.write(self.root, SET, '{"gates": "ask", "why": "rule-only was tried"}\n')
        self.assertEqual(self.note(), self.guarded(GUARDS_CC, GUARD_ASK))

    def test_a_session_folder_reached_by_a_link_is_the_top_folder(self):
        self.versions("0.2.0", "0.2.0")
        link = os.path.join(self.tmp.name, "link")
        os.symlink(self.root, link)
        self.assertEqual(self.note(cwd=link), [GUARDS_CC])

    def test_the_gate_is_read_by_its_words(self):
        self.versions("0.2.0", "0.2.0")
        self.write(self.root, SET, '{"gates": "rule-only"}\n')
        self.assertEqual(self.note(), self.guarded("reverse-ponytail guards: a commit, a push or a write to GitHub rests "
                                                   "on the core's rules (gates: rule-only)" + HOLDS, GUARD_RULE_ONLY))


@unittest.skipUnless(windows_temp(), "Windows PowerShell is not reachable from here")
class ReplacePowerShell(Replace):
    """Each case of Replace, on Windows: load.py through run.ps1, under the Windows Python it finds."""

    windows = True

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
                               self.win(os.path.join(self.plugin, "hooks", "run.ps1")), "load"],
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

    def test_a_session_folder_reached_by_a_link_is_the_top_folder(self):
        self.skipTest("a WSL link is no folder to Windows")

    def test_a_worktree_finds_its_repositorys_hooks(self):
        self.skipTest("a worktree WSL's git makes is no repository to Windows' git; test_an_absolute_hooks_path_is_read "
                      "reads the same code")

    def native(self, path):
        return self.win(path).replace("\\", "/")

    def test_a_hook_git_cannot_run_is_named(self):
        self.skipTest("git for Windows runs a hook whatever its mode")



class LoadEdges(Replace):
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
        self.assertEqual(self.note(), self.guarded(GUARDS_CC, GUARD_ASK))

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


class UpdateCheck(unittest.TestCase):
    """#5, part 3: at a session's start, the local rules a core newer than the local workflow's `Core:` line
    may have made stale, read from the changelog's Added, Changed and Retired lines. Each case runs the hook
    from a throwaway plugin folder, as Replace does, in Claude Code unless it says Codex."""

    LOG = ("# Changes\n\nFrom 0.2.0 on, lines name their key first; rule.wording is free text here.\n\n"
           "## 0.2.0\n\n"
           "- Changed [rule.learnings](WORKFLOW.md#rule.learnings): proposed for the core too, as rule.push says. From reverse-ponytail#5.\n"
           "- Added [rule.wise](WORKFLOW.md#rule.wise): a lesson a project proposed. From reverse-ponytail#12.\n"
           "- Changed [adapter.testrun](WORKFLOW.md#adapter.testrun): its timeout. From reverse-ponytail#5.\n"
           "- Background [rule.release](WORKFLOW.md#rule.release): a case. From reverse-ponytail#5.\n\n"
           "## 0.1.0\n\nEvery rule is new: rule.push, rule.release, rule.learnings.\n")
    RULES = ('- <a id="localrule.4.oneline"></a>**localrule.4.oneline:** Changes [rule.learnings](core/WORKFLOW.md#rule.learnings): one line.\n'
             '- <a id="localrule.5.pushed"></a>**localrule.5.pushed:** Changes `rule.push`: pushed at night.\n'
             '- <a id="localrule.6.old"></a>**localrule.6.old:** Retired in core 0.1.0: it read `rule.learnings`.\n'
             '- <a id="localrule.7.wise"></a>**localrule.7.wise:** A lesson any project needs. Proposed for core: reverse-ponytail#12.\n'
             '- <a id="localrule.8.tail"></a>**localrule.8.tail:** As `ar.rule.9.3` and `xrule.learnings` say.\n'
             '- <a id="localrule.9.release"></a>**localrule.9.release:** Changes `rule.release`: released monthly.\n'
             '- <a id="localrule.10.notyet"></a>**localrule.10.notyet:** A lesson. Proposed for core: reverse-ponytail#99.\n'
             '- <a id="localrule.11.cited"></a>**localrule.11.cited:** As reverse-ponytail#12 decided, and `rule.learningsmore` says.\n'
             '\nA paragraph after the list, naming rule.learnings.\n')
    SETTINGS = ("- Full test run ([adapter.testrun](core/WORKFLOW.md#adapter.testrun)): `make test`.\n"
                "- Labels ([setting.labels](core/WORKFLOW.md#setting.labels)): bug, and the rest.\n")
    BACKGROUND = "- **[localrule.4.oneline](#localrule.4.oneline): one line.** It once said rule.learnings twice.\n"
    HEAD = ("reverse-ponytail: this project's local workflow was last checked against core {h}, and the core is {c}. "
            "Before any other work, put each local rule below to the owner as remove, keep or reword, with the changelog "
            "line that named it (rule.coreupdate); then raise its `Core:` line to {c} on the owner's yes.")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = os.path.realpath(self.tmp.name)
        self.root, self.plugin = os.path.join(base, "project"), os.path.join(base, "plugin")
        for d in ("hooks", "lib"):
            os.makedirs(os.path.join(self.plugin, d))
        shutil.copy(os.path.join(HOOKS, "run.sh"), os.path.join(self.plugin, "hooks", "run.sh"))
        shutil.copy(os.path.join(LIB, "load.py"), os.path.join(self.plugin, "lib", "load.py"))
        os.makedirs(self.root)
        subprocess.run(["git", "init", "-q", self.root], check=True, timeout=60, env=clean_env())
        for path, body in GUARD_FILES.items():
            self.write(self.root, path, body)
        for name in ("commit-msg", "pre-push"):
            self.write(self.root, ".git/hooks/" + name, GIT_HOOK)
            os.chmod(os.path.join(self.root, ".git", "hooks", name), 0o755)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, folder, path, body):
        full = os.path.join(folder, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8", newline="") as f:
            f.write(body)

    def project(self, core="0.2.0", header="0.1.0", log=None, rules=None, settings=None, carry=None, crlf=False):
        """The copy is core `core`, the plugin's core `carry` (the copy's by default); the local workflow's
        `Core:` line says `header`, none when it is None."""
        log = self.LOG if log is None else log
        local = ("# Local workflow\n\n" + (f"Core: {header}, the copy beside this file.\n\n" if header else "")
                 + "## Settings\n\n" + (self.SETTINGS if settings is None else settings)
                 + "\n## 1. Take the issue\n\n" + (self.RULES if rules is None else rules)
                 + "\n### Where these come from\n\n" + self.BACKGROUND)
        eol = (lambda s: s.replace("\n", "\r\n")) if crlf else (lambda s: s)
        self.write(self.plugin, "core/WORKFLOW.md", f"<!-- reverse-ponytail core {carry or core} -->\n\nRules.\n")
        self.write(self.plugin, "core/CHANGES.md", eol(log))
        self.write(self.root, COPY, eol(f"<!-- reverse-ponytail core {core} -->\n\nRules.\n"))
        self.write(self.root, ".reverse-ponytail/core/CHANGES.md", eol(log))
        self.write(self.root, LOCAL, eol(local))

    def run_hook(self, codex=False):
        env = dict(clean_env(), CLAUDE_PLUGIN_ROOT=self.plugin)
        if codex:
            env["PLUGIN_ROOT"] = self.plugin
        r = subprocess.run(["sh", os.path.join(self.plugin, "hooks", "run.sh"), "load"],
                           input=json.dumps({"cwd": self.root}), capture_output=True, text=True, timeout=60, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"] if codex else r.stdout

    def listed(self, codex=False):
        """The update check's lines: its first line, and each line of the list under it."""
        out = self.run_hook(codex).split("\n")
        start = [i for i, line in enumerate(out) if "local workflow was last checked" in line
                 or "has no `Core:` line" in line]
        if not start:
            return []
        lines = [out[start[0]]]
        for line in out[start[0] + 1:]:
            if not line.startswith("- "):
                break
            lines.append(line)
        return lines

    def test_a_rule_naming_a_changed_key_is_listed_with_its_version_in_both_agents(self):
        self.project()
        want = [self.HEAD.format(h="0.1.0", c="0.2.0"),
                "- the Settings line for adapter.testrun names adapter.testrun, changed in 0.2.0.",
                "- localrule.4.oneline names rule.learnings, changed in 0.2.0.",
                "- localrule.7.wise was proposed as reverse-ponytail#12, which 0.2.0 took in."]
        self.assertEqual(self.listed(), want)
        self.assertEqual(self.listed(codex=True), want)

    def test_what_is_not_read_lists_nothing(self):
        # rule.push, named in the 0.2.0 line's words, in the section's paragraph and in 0.1.0; a retired rule;
        # ar.rule.9.3 and xrule.learnings, which only end in a key; a background; a rule naming only what a
        # Background line names; one proposed in an issue no newer core took in; one citing a taken-in issue
        # with no mark, and a longer key a changed one begins (rule.learningsmore), followed by a paragraph
        # after the list that names a changed key; a Settings line whose key nothing changed.
        self.project()
        got = "\n".join(self.listed())
        for name in ("localrule.5.pushed", "localrule.6.old", "localrule.8.tail", "localrule.9.release",
                     "localrule.10.notyet", "localrule.11.cited", "setting.labels", "rule.release"):
            self.assertNotIn(name, got)

    def test_a_line_changing_a_key_that_ends_another_names_only_its_own(self):
        self.project(log="# Changes\n\n## 0.2.0\n\n- Changed [rule.9.3](WORKFLOW.md#rule.9.3): x. From reverse-ponytail#5.\n")
        self.assertEqual(self.listed()[1:], [])
        self.assertIn("No local rule names what changed", self.listed()[0])

    def test_each_version_between_header_and_core_is_read_and_a_rule_gets_one_line(self):
        log = self.LOG.replace("## 0.2.0", "## 0.3.0\n\n- Retired [rule.push](WORKFLOW.md#rule.push): gone. From "
                               "reverse-ponytail#20.\n- Changed [rule.learnings](WORKFLOW.md#rule.learnings): again. From "
                               "reverse-ponytail#21.\n\n## 0.2.0", 1)
        rules = self.RULES.replace("Changes `rule.push`: pushed", "Changes `rule.push` and [rule.learnings](x#rule.learnings): pushed")
        self.project(core="0.3.0", log=log, rules=rules)
        got = self.listed()
        self.assertEqual(got[0], self.HEAD.format(h="0.1.0", c="0.3.0"))
        self.assertIn("- localrule.4.oneline names rule.learnings, changed in 0.3.0 and 0.2.0.", got)
        self.assertIn("- localrule.5.pushed names rule.push, retired in 0.3.0; rule.learnings, changed in 0.3.0 and 0.2.0.", got)
        self.project(core="0.3.0", header="0.2.0", log=log, rules=rules)
        self.assertIn("- localrule.4.oneline names rule.learnings, changed in 0.3.0.", self.listed())

    def test_a_section_newer_than_the_core_is_not_read(self):
        self.project(log=self.LOG.replace("## 0.2.0", "## 0.4.0\n\n- Changed [rule.push](WORKFLOW.md#rule.push): x. From "
                                                       "reverse-ponytail#30.\n\n## 0.2.0", 1))
        self.assertNotIn("localrule.5.pushed", "\n".join(self.listed()))

    def test_the_header_and_the_core_the_same_say_nothing(self):
        self.project(header="0.2.0")
        self.assertEqual(self.listed(), [])
        self.assertEqual(self.run_hook().splitlines(), [GUARDS_CC])

    def test_a_header_spelled_short_is_the_same_version(self):
        self.project(header="0.2")
        self.assertEqual(self.listed(), [])
        # 0.1 is 0.1.0: its section, which here changes rule.push, is not newer than the header.
        log = self.LOG.replace("Every rule is new: rule.push, rule.release, rule.learnings.",
                               "- Changed [rule.push](WORKFLOW.md#rule.push): x. From reverse-ponytail#3.")
        self.project(header="0.1", log=log)
        got = self.listed()
        self.assertEqual(got[0], self.HEAD.format(h="0.1", c="0.2.0"))
        self.assertIn("- localrule.4.oneline names rule.learnings, changed in 0.2.0.", got)
        self.assertNotIn("localrule.5.pushed", "\n".join(got))

    def test_a_core_line_past_the_first_20_lines_is_not_read(self):
        self.project(header=None)
        path = os.path.join(self.root, LOCAL)
        with open(path, encoding="utf-8") as f:
            body = f.read()
        self.write(self.root, LOCAL, body.replace("## Settings", "\n" * 20 + "Core: 0.1.0, too far down.\n\n## Settings", 1))
        self.assertIn("has no `Core:` line in its first 20 lines", self.listed()[0])

    def test_a_missing_changelog_says_the_check_cannot_run(self):
        self.project()
        os.remove(os.path.join(self.root, ".reverse-ponytail/core/CHANGES.md"))
        self.assertIn(".reverse-ponytail/core/CHANGES.md, the core's changelog, is missing, so the local rules core 0.2.0 "
                      "may have made stale since 0.1.0 cannot be listed.", self.run_hook())

    def test_a_fenced_example_in_the_changelog_is_not_a_change(self):
        self.project(log=self.LOG.replace("- Background", "```markdown\n- Changed [rule.push](WORKFLOW.md#rule.push): an "
                                                         "example.\n```\n- Background", 1))
        self.assertNotIn("localrule.5.pushed", "\n".join(self.listed()))

    def test_a_header_newer_than_the_core_says_nothing(self):
        self.project(header="0.3.0")
        self.assertEqual(self.listed(), [])

    def test_no_core_line_says_the_check_cannot_run(self):
        self.project(header=None)
        self.assertEqual(self.listed(), [f"reverse-ponytail: {LOCAL} has no `Core:` line in its first 20 lines, so the "
                                         "rules a newer core may have made stale cannot be listed: once its rules are "
                                         "checked against core 0.2.0, add the line `Core: 0.2.0` under its title, on "
                                         "the owner's yes."])

    def test_nothing_matching_says_to_raise_the_header(self):
        self.project(rules="", settings="")
        self.assertEqual(self.listed(), ["reverse-ponytail: this project's local workflow was last checked against core "
                                         "0.1.0, and the core is 0.2.0. No local rule names what changed: raise its "
                                         "`Core:` line to 0.2.0 on the owner's yes (rule.coreupdate)."])

    def test_windows_line_endings_list_the_same(self):
        self.project()
        want = self.listed()
        self.project(crlf=True)
        self.assertEqual([line.rstrip("\r") for line in self.listed()], want)

    def long_matches(self):
        """25 local rules, each naming the 20 long keys a 0.2.0 changed: each rule's line holds about 1,800
        characters, far past the note's room together. (changelog, rules)"""
        keys = [f"rule.{'k' * 60}{n}" for n in range(20)]
        log = self.LOG.replace("- Background", "".join(f"- Changed [{k}](WORKFLOW.md#{k}): x. From reverse-ponytail#5.\n"
                                                       for k in keys) + "- Background", 1)
        rules = "".join(f'- <a id="localrule.{n}.many"></a>**localrule.{n}.many:** Changes '
                        + ", ".join(f"`{k}`" for k in keys) + ".\n" for n in range(100, 125))
        return log, rules

    def test_many_matches_are_cut_by_the_room_left_with_one_line_last(self):
        log, rules = self.long_matches()
        self.project(log=log, rules=rules, settings="")
        out = self.run_hook()
        self.assertLess(len(out), 10000)
        got = self.listed()
        self.assertGreater(len(got), 3)
        self.assertEqual(got[-1], f"- and {25 - (len(got) - 2)} more local rules name keys this core touched; the "
                                  "changelog's lines newer than 0.1.0 name them.")
        self.assertEqual(got[1], "- localrule.100.many names " + "; ".join(f"rule.{'k' * 60}{n}, changed in 0.2.0"
                                                                         for n in range(20)) + ".")

    def test_at_a_start_that_replaces_the_copy_every_gap_and_a_long_changelog_stay_under_the_cap(self):
        # Every gap the note can hold in Claude Code: guard files and git's hooks missing; a long changelog.
        for path in (".claude/settings.json", ".claude/settings.local.json", ".git/hooks/commit-msg", ".git/hooks/pre-push"):
            os.remove(os.path.join(self.root, path))
        log, rules = self.long_matches()
        log = log.replace("- Background", "A line of change.\n" * 400 + "- Background", 1)
        self.project(core="0.1.0", carry="0.2.0", log=log, rules=rules, settings="")
        out = self.run_hook()
        self.assertLess(len(out), 10000)
        self.assertIn("[cut here: the whole is in .reverse-ponytail/core/CHANGES.md]", out)
        self.assertIn("git's commit-msg hook is missing", out)
        self.assertTrue(self.listed()[-1].startswith("- and "), self.listed()[-1])

    def test_after_a_replacement_its_lines_come_first_unchanged(self):
        self.project(core="0.1.0", carry="0.2.0")
        out = self.run_hook().split("\n")
        self.assertEqual(out[1], 'reverse-ponytail: the copy of the core went from 0.1.0 to 0.2.0 and is uncommitted: '
                                 'commit it on its own, "core 0.1.0 to 0.2.0", on the owner\'s yes, staged by path.')
        at = out.index(self.HEAD.format(h="0.1.0", c="0.2.0"))
        self.assertIn("ask the owner for a /clear", out[at - 1])
        self.assertIn("- localrule.4.oneline names rule.learnings, changed in 0.2.0.", out[at:])

    def test_the_cores_own_repository_reads_its_root_files(self):
        self.project()
        os.remove(os.path.join(self.root, COPY))
        os.remove(os.path.join(self.root, ".reverse-ponytail/core/CHANGES.md"))
        self.write(self.root, "WORKFLOW.md", "<!-- reverse-ponytail core 0.2.0 -->\n\nThe root.\n")
        self.write(self.root, "CHANGES.md", self.LOG)
        self.assertIn("- localrule.4.oneline names rule.learnings, changed in 0.2.0.", self.listed())


class Entry(unittest.TestCase):
    """The plugin's hooks.json: one SessionStart entry, each side's command starting the launcher (#17), and
    the command guard's PreToolUse entry (#29)."""

    def test_the_entry(self):
        with open(os.path.join(HOOKS, "hooks.json"), encoding="utf-8") as f:
            hooks = json.load(f)["hooks"]
        self.assertEqual(list(hooks), ["SessionStart", "PreToolUse"])
        [group] = hooks["SessionStart"]
        self.assertEqual(group["matcher"], "^(startup|clear|compact)$")
        [entry] = group["hooks"]
        self.assertEqual(entry["additionalContextLimit"], 0)
        self.assertEqual(entry["timeout"], 30)
        self.assertEqual(entry["command"], 'sh "${CLAUDE_PLUGIN_ROOT}/hooks/run.sh" load')
        self.assertEqual(entry["commandWindows"],
                         'powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/hooks/run.ps1" load')

    def test_the_guards_entry(self):
        with open(os.path.join(HOOKS, "hooks.json"), encoding="utf-8") as f:
            [group] = json.load(f)["hooks"]["PreToolUse"]
        # Claude Code's Bash and Monitor tools, and Codex's shell tool, which Codex names Bash.
        self.assertEqual(group["matcher"], "^(Bash|Monitor)$")
        [entry] = group["hooks"]
        self.assertEqual(entry["timeout"], 10)
        self.assertEqual(entry["command"], 'sh "${CLAUDE_PLUGIN_ROOT}/hooks/run.sh" guard')
        # On Windows the guard steps aside until #28 (issue29.question.6).
        self.assertEqual(entry["commandWindows"], "cmd /c exit 0")


class ThisRepository(unittest.TestCase):
    def run_hook(self):
        return subprocess.run(["sh", os.path.join(HOOKS, "run.sh"), "load"], input=json.dumps({"cwd": ROOT}),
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
                               win(os.path.join(HOOKS, "run.ps1")), "load"], input=json.dumps({"cwd": win(ROOT)}),
                              capture_output=True, text=True, encoding="utf-8", timeout=120, env=env, cwd=ROOT)



if __name__ == "__main__":
    unittest.main()
